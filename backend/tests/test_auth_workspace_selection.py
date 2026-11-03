"""The active workspace comes from the token, and is only ever one the user
is a member of. Regression for 2026-11-02: a superadmin's /auth/me reported a
workspace (from `last_org_id`) that their org-less token couldn't use, so the
dashboard was empty and every /portfolio call returned 403; and a refresh
token kept minting access to a workspace whose membership had ended."""

from sqlalchemy import delete, select

from app.auth import jwt as jwt_service
from app.auth.security import hash_password
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.user import User


def _register(raw_client, email):
    response = raw_client.post("/auth/register", json={"email": email, "password": "SecurePass123"})
    assert response.status_code == 201
    return response.json()


def _user(db_session, email) -> User:
    return db_session.scalar(select(User).where(User.email == email))


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_superadmin_without_membership_sees_no_stale_workspace(raw_client, db_session):
    # A superadmin whose last_org_id still points at a workspace they no
    # longer belong to (e.g. their membership row was removed).
    body = _register(raw_client, "stale-admin@example.com")
    user = _user(db_session, "stale-admin@example.com")
    user.password_hash = hash_password("AdminPass123")
    user.is_platform_admin = True
    user.platform_role = "superadmin"
    db_session.execute(delete(Membership).where(Membership.user_id == user.id))
    db_session.commit()
    assert user.last_org_id is not None and str(user.last_org_id) == body["org"]["id"]

    login = raw_client.post("/auth/login", json={"email": "stale-admin@example.com", "password": "AdminPass123"})
    assert login.status_code == 200 and login.json()["org"] is None

    me = raw_client.get("/auth/me", headers=_bearer(login.json()["access_token"])).json()
    assert me["org"] is None and me["entitlements"] is None  # was: the stale "Mini - Trial" workspace
    assert me["is_platform_admin"] is True
    # And the tenant routes refuse that token, consistent with /auth/me.
    assert raw_client.get("/portfolio/accounts", headers=_bearer(login.json()["access_token"])).status_code == 403


def test_me_reports_the_tokens_workspace(raw_client):
    body = _register(raw_client, "member@example.com")
    me = raw_client.get("/auth/me", headers=_bearer(body["access_token"])).json()
    assert me["org"]["id"] == body["org"]["id"]


def test_refresh_refuses_a_workspace_the_user_has_left(raw_client, db_session):
    body = _register(raw_client, "leaver@example.com")
    user = _user(db_session, "leaver@example.com")
    db_session.execute(delete(Membership).where(Membership.user_id == user.id))
    db_session.commit()

    response = raw_client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert response.status_code == 401
    assert "No organization" in response.json()["detail"]


def test_refresh_falls_back_to_the_single_remaining_workspace(raw_client, db_session):
    first = _register(raw_client, "two-orgs@example.com")
    other_owner = _register(raw_client, "other-owner@example.com")
    user = _user(db_session, "two-orgs@example.com")
    other_org_id = other_owner["org"]["id"]
    # Member of a second workspace, then removed from the first (last_org_id).
    from uuid import UUID

    db_session.add(Membership(org_id=UUID(other_org_id), user_id=user.id, role="viewer"))
    db_session.execute(
        delete(Membership).where(Membership.user_id == user.id, Membership.org_id == UUID(first["org"]["id"]))
    )
    db_session.commit()

    response = raw_client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert response.status_code == 200
    assert response.json()["org"]["id"] == other_org_id
    claims = jwt_service.decode_access_claims(response.json()["access_token"])
    assert claims["org_id"] == other_org_id
    db_session.expire_all()
    assert str(_user(db_session, "two-orgs@example.com").last_org_id) == other_org_id


def test_refresh_keeps_a_valid_workspace(raw_client):
    body = _register(raw_client, "stays@example.com")
    response = raw_client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert response.status_code == 200
    assert response.json()["org"]["id"] == body["org"]["id"]


def test_superadmin_refresh_without_membership_gets_a_platform_token(raw_client, db_session):
    body = _register(raw_client, "admin-refresh@example.com")
    user = _user(db_session, "admin-refresh@example.com")
    user.is_platform_admin = True
    user.platform_role = "superadmin"
    db_session.execute(delete(Membership).where(Membership.user_id == user.id))
    db_session.commit()

    response = raw_client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert response.status_code == 200
    assert response.json()["org"] is None
    claims = jwt_service.decode_access_claims(response.json()["access_token"])
    assert claims["org_id"] is None and claims["platform"] is True
    assert db_session.get(Organization, user.last_org_id) is not None  # the org itself is untouched

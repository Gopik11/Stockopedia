import uuid

from fastapi.testclient import TestClient

from app.auth.bootstrap import bootstrap_superadmin
from app.db.models.membership import Membership
from app.db.models.organization import Organization
from app.db.models.subscription import Subscription
from app.db.models.user import User
from app.main import app


def _register(raw_client, email, password="SecurePass123", **extra):
    return raw_client.post("/auth/register", json={"email": email, "password": password, **extra})


def test_register_defaults_to_mini_with_trial_entitlements(raw_client):
    response = _register(raw_client, "mini-signup@example.com")

    assert response.status_code == 201
    body = response.json()
    assert body["org"]["name"] == "mini-signup@example.com workspace"
    assert body["entitlements"]["edition"] == "mini"
    assert body["entitlements"]["access"] is True
    assert body["entitlements"]["features"]["labs"] is False
    assert body["entitlements"]["role"] == "owner"


def test_register_rejects_self_serve_enterprise(raw_client):
    """Enterprise is operator-provisioned only (POST /platform/orgs) — public
    self-serve register can never grant it, no matter what plan_code is sent."""
    response = _register(raw_client, "enterprise-signup@example.com", org_name="Big Co", plan_code="enterprise")

    assert response.status_code == 422
    assert "Enterprise isn't available" in response.json()["detail"]


def test_register_rejects_internal_plan(raw_client):
    response = _register(raw_client, "sneaky@example.com", plan_code="internal")
    assert response.status_code == 422


def test_login_returns_org_and_entitlements(raw_client):
    _register(raw_client, "login-org@example.com")
    response = raw_client.post("/auth/login", json={"email": "login-org@example.com", "password": "SecurePass123"})

    assert response.status_code == 200
    body = response.json()
    assert body["org"]["slug"]
    assert body["entitlements"]["access"] is True


def test_login_denied_when_subscription_has_no_access(raw_client, db_session):
    _register(raw_client, "past-org@example.com")
    user = db_session.query(User).filter(User.email == "past-org@example.com").one()
    org = db_session.get(Organization, user.last_org_id)
    subscription = db_session.query(Subscription).filter(Subscription.org_id == org.id).one()
    subscription.status = "canceled"
    db_session.commit()

    response = raw_client.post("/auth/login", json={"email": "past-org@example.com", "password": "SecurePass123"})

    assert response.status_code == 402
    assert response.json()["entitlements"]["access"] is False


def test_me_endpoint_includes_org_and_entitlements(raw_client):
    register_response = _register(raw_client, "me-org@example.com")
    token = register_response.json()["access_token"]

    response = raw_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["org"]["slug"]
    assert body["entitlements"]["role"] == "owner"
    assert body["is_platform_admin"] is False


def test_tenant_token_cannot_access_platform_routes(raw_client):
    register_response = _register(raw_client, "tenant-only@example.com")
    token = register_response.json()["access_token"]

    response = raw_client.get("/platform/orgs", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


def test_superadmin_can_list_and_patch_org_subscription(raw_client, db_session):
    register_response = _register(raw_client, "customer@example.com")
    org_id = register_response.json()["org"]["id"]

    admin = User(email="admin@stocknova.internal", password_hash="x", is_platform_admin=True, platform_role="superadmin")
    db_session.add(admin)
    db_session.commit()
    admin_token = _issue_admin_token(admin.id)

    list_response = raw_client.get("/platform/orgs", headers={"Authorization": f"Bearer {admin_token}"})
    assert list_response.status_code == 200
    assert any(o["id"] == org_id for o in list_response.json())

    before = raw_client.get(f"/platform/orgs/{org_id}", headers={"Authorization": f"Bearer {admin_token}"}).json()
    starting_ver = before["entitlements_ver"]

    patch_response = raw_client.patch(
        f"/platform/orgs/{org_id}/subscription",
        json={"plan_code": "enterprise"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert patch_response.status_code == 200
    body = patch_response.json()
    assert body["plan_code"] == "enterprise"
    assert body["entitlements_ver"] == starting_ver + 1
    assert body["entitlements"]["edition"] == "enterprise"


def test_entitlements_ver_bump_makes_stale_token_return_409(raw_client, db_session):
    register_response = _register(raw_client, "stale-token@example.com")
    org_id = register_response.json()["org"]["id"]
    access_token = register_response.json()["access_token"]

    org = db_session.get(Organization, uuid.UUID(org_id))
    org.entitlements_ver += 1
    db_session.commit()

    response = raw_client.get("/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert response.status_code == 409
    assert response.json()["code"] == "entitlements_stale"


def test_invite_over_seat_limit_returns_402(raw_client, db_session):
    register_response = _register(raw_client, "owner-seats@example.com", org_name="Seat Co", plan_code="mini")
    owner_token = register_response.json()["access_token"]
    org_id = register_response.json()["org"]["id"]

    org = db_session.get(Organization, uuid.UUID(org_id))
    org.seat_limit_override = 1
    db_session.commit()

    for i in range(2):
        raw_client.post("/auth/register", json={"email": f"invitee{i}@example.com", "password": "SecurePass123"})

    response = raw_client.post(
        "/org/invites",
        json={"email": "invitee0@example.com", "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert response.status_code == 402


def test_invite_adds_existing_user_as_member(raw_client):
    register_response = _register(raw_client, "team-owner@example.com", org_name="Team Co")
    owner_token = register_response.json()["access_token"]
    raw_client.post("/auth/register", json={"email": "teammate@example.com", "password": "SecurePass123"})

    response = raw_client.post(
        "/org/invites",
        json={"email": "teammate@example.com", "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )

    assert response.status_code == 201
    assert response.json()["member"]["role"] == "viewer"

    members = raw_client.get("/org/members", headers={"Authorization": f"Bearer {owner_token}"})
    assert members.status_code == 200
    assert any(m["email"] == "teammate@example.com" for m in members.json()["members"])


def test_billing_plans_endpoint_only_returns_public_plans(raw_client):
    response = raw_client.get("/billing/plans")
    assert response.status_code == 200
    codes = {plan["code"] for plan in response.json()}
    assert codes == {"mini", "enterprise"}


def test_bootstrap_superadmin_promotes_existing_user(db_session, monkeypatch):
    from app.core.config import settings

    user = User(email="promote-me@example.com", password_hash="x")
    db_session.add(user)
    db_session.commit()

    monkeypatch.setattr(settings, "STOCKNOVA_SUPERADMIN_EMAIL", "promote-me@example.com")
    monkeypatch.setattr(settings, "STOCKNOVA_SUPERADMIN_PASSWORD", "")

    bootstrap_superadmin(db_session)

    db_session.refresh(user)
    assert user.is_platform_admin is True
    assert user.platform_role == "superadmin"


def _issue_admin_token(user_id) -> str:
    from app.auth.jwt import create_access_token

    return create_access_token(user_id, claims={"org_id": None, "platform": True, "role": "superadmin"})


def test_platform_admin_with_no_org_can_log_in_through_the_real_endpoint(raw_client, db_session):
    from app.auth.security import hash_password

    admin = User(
        email="real-login-admin@example.com",
        password_hash=hash_password("AdminPass123"),
        is_platform_admin=True,
        platform_role="superadmin",
    )
    db_session.add(admin)
    db_session.commit()

    response = raw_client.post("/auth/login", json={"email": "real-login-admin@example.com", "password": "AdminPass123"})

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["org"] is None


def test_ops_report_reflects_real_registered_data(raw_client, db_session):
    _register(raw_client, "ops-report-user@example.com")

    admin = User(email="ops-report-admin@example.com", password_hash="x", is_platform_admin=True, platform_role="superadmin")
    db_session.add(admin)
    db_session.commit()
    admin_token = _issue_admin_token(admin.id)

    response = raw_client.get("/platform/reports/overview", headers={"Authorization": f"Bearer {admin_token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["total_orgs"] >= 1
    assert body["total_users"] >= 1
    assert body["orgs_by_plan"].get("mini", 0) >= 1
    assert body["orgs_by_subscription_status"].get("trialing", 0) >= 1
    assert body["new_orgs_last_7_days"] >= 1
    assert body["total_seats_used"] >= 1
    # A fresh trialing Mini org contributes nothing to MRR yet — no assertion
    # on the exact figure (other tests may have created active subscriptions),
    # just that it's a real non-negative number, never fabricated.
    assert body["estimated_mrr_cents"] >= 0


def test_ops_report_requires_platform_admin(raw_client):
    tenant = _register(raw_client, "ops-report-tenant@example.com")
    token = tenant.json()["access_token"]

    response = raw_client.get("/platform/reports/overview", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403

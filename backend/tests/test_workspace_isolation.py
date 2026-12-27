"""The acceptance tests the multi-tenant book-schema master prompt explicitly
required: cross-workspace isolation, invited-member visibility, platform-admin
lockout from tenant data, and personal-workspace register semantics."""
import uuid

from app.auth.jwt import create_access_token, decode_access_claims
from app.db.models.organization import Organization


def test_user_a_cannot_read_user_b_account_by_id(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Alice Book"}).json()["id"]

    response = second_client.get(f"/portfolio/accounts/{account_id}")

    assert response.status_code == 404


def test_user_a_cannot_record_a_trade_against_user_b_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Alice Book"}).json()["id"]

    response = second_client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": "AAPL", "trade_type": "BUY",
            "quantity": 1, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
        },
    )

    assert response.status_code == 404


def test_user_a_cannot_delete_user_b_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Alice Book"}).json()["id"]

    response = second_client.delete(f"/portfolio/accounts/{account_id}")

    assert response.status_code == 404
    assert client.get(f"/portfolio/accounts/{account_id}").status_code == 200


def test_invited_viewer_sees_the_inviting_workspaces_accounts_not_their_own(raw_client, db_session):
    owner = raw_client.post("/auth/register", json={"email": "owner-iso@example.com", "password": "SecurePass123"})
    owner_token = owner.json()["access_token"]

    # This test is about membership/workspace visibility, not account limits —
    # raise the owner's org past Mini's real 1-account cap so it can hold both
    # the auto-provisioned "Personal" account and "Firm Book" below.
    owner_org_id = uuid.UUID(decode_access_claims(owner_token)["org_id"])
    org = db_session.get(Organization, owner_org_id)
    org.account_limit_override = 5
    db_session.commit()

    account_id = raw_client.post(
        "/portfolio/accounts", json={"name": "Firm Book"}, headers={"Authorization": f"Bearer {owner_token}"}
    ).json()["id"]

    raw_client.post("/auth/register", json={"email": "viewer-iso@example.com", "password": "SecurePass123"})
    invite = raw_client.post(
        "/org/invites",
        json={"email": "viewer-iso@example.com", "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert invite.status_code == 201

    # The invited viewer's own token still carries their personal workspace's
    # org_id, not the firm's — switch-org is required to actually see the
    # firm's accounts, matching "JWT org_id is the only tenant key".
    viewer_login = raw_client.post("/auth/login", json={"email": "viewer-iso@example.com", "password": "SecurePass123"})
    viewer_token = viewer_login.json()["access_token"]
    owner_accounts = raw_client.get("/portfolio/accounts", headers={"Authorization": f"Bearer {owner_token}"}).json()
    # 2: the auto-provisioned "Personal" account from registration, plus "Firm Book".
    assert len(owner_accounts) == 2  # sanity: owner's own token still sees the firm account

    firm_org_id = _org_id_from_token(owner_token)
    switch = raw_client.post(
        "/auth/switch-org",
        json={"org_id": firm_org_id},
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert switch.status_code == 200
    new_viewer_token = switch.json()["access_token"]

    accounts = raw_client.get("/portfolio/accounts", headers={"Authorization": f"Bearer {new_viewer_token}"}).json()
    assert len(accounts) == 2
    assert account_id in [a["id"] for a in accounts]


def _org_id_from_token(token: str) -> str:
    from app.auth.jwt import decode_access_claims

    return decode_access_claims(token)["org_id"]


def test_platform_admin_without_org_cannot_list_tenant_positions(raw_client, db_session):
    from app.auth.security import hash_password
    from app.db.models.user import User

    tenant = raw_client.post("/auth/register", json={"email": "tenant-lockout@example.com", "password": "SecurePass123"})
    tenant_token = tenant.json()["access_token"]
    raw_client.post(
        "/portfolio/accounts",
        json={"name": "Tenant Book"},
        headers={"Authorization": f"Bearer {tenant_token}"},
    )

    admin = User(email="lockout-admin@example.com", password_hash=hash_password("AdminPass123"), is_platform_admin=True, platform_role="superadmin")
    db_session.add(admin)
    db_session.commit()
    admin_token = create_access_token(admin.id, claims={"org_id": None, "platform": True, "role": "superadmin"})

    response = raw_client.get("/portfolio/accounts", headers={"Authorization": f"Bearer {admin_token}"})

    assert response.status_code == 403


def test_personal_register_creates_one_personal_workspace_with_mini_entitlements_and_one_account(raw_client):
    response = raw_client.post("/auth/register", json={"email": "solo-investor@example.com", "password": "SecurePass123"})

    assert response.status_code == 201
    body = response.json()
    assert body["org"]["name"] == "solo-investor@example.com workspace"
    assert body["entitlements"]["edition"] == "mini"
    assert body["entitlements"]["access"] is True

    token = body["access_token"]
    org_response = raw_client.get("/org", headers={"Authorization": f"Bearer {token}"})
    assert org_response.status_code == 200
    assert org_response.json()["kind"] == "personal"
    assert org_response.json()["display_name"] == "solo-investor"

    accounts = raw_client.get("/portfolio/accounts", headers={"Authorization": f"Bearer {token}"})
    assert accounts.status_code == 200
    # Mini is auto-provisioned exactly one account at registration (see
    # app.auth.service.register_user) — no manual account-creation step needed.
    assert [a["name"] for a in accounts.json()] == ["Personal"]


def test_public_register_never_requires_an_organization_name(raw_client):
    """No org_name in the request body at all — the whole point of a personal
    workspace is that an individual never has to name a company."""
    response = raw_client.post("/auth/register", json={"email": "no-org-name@example.com", "password": "SecurePass123"})
    assert response.status_code == 201
    assert response.json()["org"]["id"]


def test_removed_workspace_member_loses_access_immediately(client, db_session):
    from app.auth.jwt import decode_access_claims
    from app.db.models.membership import Membership

    claims = decode_access_claims(client.auth_token)
    org_id = uuid.UUID(claims["org_id"])
    user_id = uuid.UUID(claims["sub"]) if claims.get("sub") else None
    if user_id is None:
        from app.auth.jwt import decode_token
        user_id = decode_token(client.auth_token, expected_type="access")

    membership = db_session.query(Membership).filter_by(org_id=org_id, user_id=user_id).one()
    db_session.delete(membership)
    db_session.commit()

    response = client.get("/portfolio/accounts")
    assert response.status_code == 403


def test_suspended_workspace_loses_tenant_access_immediately(client, db_session):
    claims = decode_access_claims(client.auth_token)
    org_id = uuid.UUID(claims["org_id"])
    organization = db_session.get(Organization, org_id)
    organization.status = "suspended"
    db_session.commit()

    response = client.get("/portfolio/accounts")
    assert response.status_code == 403

def test_watchlists_follow_token_workspace_not_mutable_last_org(raw_client):
    owner = raw_client.post("/auth/register", json={"email": "watchlist-owner@example.com", "password": "SecurePass123"})
    owner_token = owner.json()["access_token"]
    firm_org_id = _org_id_from_token(owner_token)

    raw_client.post("/auth/register", json={"email": "watchlist-member@example.com", "password": "SecurePass123"})
    personal_login = raw_client.post(
        "/auth/login", json={"email": "watchlist-member@example.com", "password": "SecurePass123"}
    )
    personal_token = personal_login.json()["access_token"]

    invite = raw_client.post(
        "/org/invites",
        json={"email": "watchlist-member@example.com", "role": "viewer"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert invite.status_code == 201

    switched = raw_client.post(
        "/auth/switch-org",
        json={"org_id": firm_org_id},
        headers={"Authorization": f"Bearer {personal_token}"},
    )
    assert switched.status_code == 200
    viewer_token = switched.json()["access_token"]
    headers_viewer = {"Authorization": f"Bearer {viewer_token}"}
    headers_personal = {"Authorization": f"Bearer {personal_token}"}
    headers_owner = {"Authorization": f"Bearer {owner_token}"}

    # Viewer membership is read-only: it cannot create or mutate watchlists.
    denied_create = raw_client.post(
        "/watchlist/lists", json={"name": "Viewer Attempt"}, headers=headers_viewer
    )
    assert denied_create.status_code == 403

    # Seed the firm-owned list as its owner, not the read-only invited member.
    created = raw_client.post("/watchlist/lists", json={"name": "Firm Research"}, headers=headers_owner)
    assert created.status_code == 201
    firm_list_id = created.json()["id"]
    item = raw_client.post(
        "/watchlist",
        json={"list_id": firm_list_id, "symbol": "AAPL"},
        headers=headers_owner,
    )
    assert item.status_code == 201
    item_id = item.json()["id"]
    denied_add = raw_client.post(
        "/watchlist",
        json={"list_id": firm_list_id, "symbol": "MSFT"},
        headers=headers_viewer,
    )
    assert denied_add.status_code == 403

    # The old personal token must remain in its original workspace even though
    # switch-org updated users.last_org_id for the newly issued firm token.
    personal_lists = raw_client.get("/watchlist/lists", headers=headers_personal)
    assert personal_lists.status_code == 200
    assert "Firm Research" not in [row["name"] for row in personal_lists.json()]

    # A personal-workspace token cannot delete a watchlist item in the firm.
    deleted = raw_client.delete(f"/watchlist/{item_id}", headers=headers_personal)
    assert deleted.status_code == 204
    firm_items = raw_client.get(f"/watchlist?list_id={firm_list_id}", headers=headers_owner)
    assert firm_items.status_code == 200
    assert [row["symbol"] for row in firm_items.json()] == ["AAPL"]


"""Real backend enforcement of Plan.account_limit / Organization.account_limit_override
(migration 0015) — Mini is capped at 3 accounts as of migration 0019 (enough for a
taxable brokerage plus a traditional and a Roth IRA in one workspace), Enterprise gets
whatever the platform admin set at provisioning time (or raised afterward)."""
from app.auth.jwt import create_access_token
from app.db.models.user import User


def _register(raw_client, email, password="SecurePass123", **extra):
    return raw_client.post("/auth/register", json={"email": email, "password": password, **extra})


def _issue_admin_token(user_id) -> str:
    return create_access_token(user_id, claims={"org_id": None, "platform": True, "role": "superadmin"})


def test_mini_can_create_three_accounts(raw_client):
    """Mini's auto-provisioned "Personal" account plus two more (e.g. a
    taxable brokerage split out, and an IRA) must not 402 — a 4th does."""
    register = _register(raw_client, "mini-cap@example.com")
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    accounts = raw_client.get("/portfolio/accounts", headers=headers).json()
    assert [a["name"] for a in accounts] == ["Personal"]

    for name in ["Traditional IRA", "Roth IRA"]:
        response = raw_client.post("/portfolio/accounts", json={"name": name}, headers=headers)
        assert response.status_code == 201, response.json()

    accounts = raw_client.get("/portfolio/accounts", headers=headers).json()
    assert len(accounts) == 3

    response = raw_client.post("/portfolio/accounts", json={"name": "Fourth Book"}, headers=headers)
    assert response.status_code == 402
    assert "Account limit reached" in response.json()["detail"]


def test_enterprise_account_limit_set_at_provisioning_is_enforced(raw_client, db_session):
    owner = _register(raw_client, "ent-account-owner@example.com")
    owner_token = owner.json()["access_token"]

    admin = User(email="account-provisioning-admin@example.com", password_hash="x", is_platform_admin=True, platform_role="superadmin")
    db_session.add(admin)
    db_session.commit()
    admin_token = _issue_admin_token(admin.id)

    provision = raw_client.post(
        "/platform/orgs",
        json={
            "name": "Acme Capital",
            "plan_code": "enterprise",
            "account_limit": 2,
            "owner_email": "ent-account-owner@example.com",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert provision.status_code == 201
    org_id = provision.json()["id"]
    assert provision.json()["entitlements"]["account_limit"] == 2

    login = raw_client.post(
        "/auth/login",
        json={"email": "ent-account-owner@example.com", "password": "SecurePass123", "org_id": org_id},
    )
    ent_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    first = raw_client.post("/portfolio/accounts", json={"name": "Book 1"}, headers=ent_headers)
    second = raw_client.post("/portfolio/accounts", json={"name": "Book 2"}, headers=ent_headers)
    assert first.status_code == 201
    assert second.status_code == 201

    third = raw_client.post("/portfolio/accounts", json={"name": "Book 3"}, headers=ent_headers)
    assert third.status_code == 402
    assert "Account limit reached" in third.json()["detail"]


def test_platform_admin_raising_account_limit_override_unblocks_creation(raw_client, db_session):
    register = _register(raw_client, "raise-limit@example.com")
    token = register.json()["access_token"]
    org_id = register.json()["org"]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Mini's default is 3 (Personal + 2 more) — fill it up before hitting the cap.
    for name in ["Second Book", "Third Book"]:
        assert raw_client.post("/portfolio/accounts", json={"name": name}, headers=headers).status_code == 201

    blocked = raw_client.post("/portfolio/accounts", json={"name": "Fourth Book"}, headers=headers)
    assert blocked.status_code == 402

    admin = User(email="raise-limit-admin@example.com", password_hash="x", is_platform_admin=True, platform_role="superadmin")
    db_session.add(admin)
    db_session.commit()
    admin_token = _issue_admin_token(admin.id)

    patch = raw_client.patch(
        f"/platform/orgs/{org_id}/subscription",
        json={"account_limit_override": 4},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert patch.status_code == 200
    assert patch.json()["entitlements"]["account_limit"] == 4

    allowed = raw_client.post("/portfolio/accounts", json={"name": "Fourth Book"}, headers=headers)
    assert allowed.status_code == 201

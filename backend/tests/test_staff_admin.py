"""Staff (platform admin) management, one-time set-password links,
change-password, sign-in rate limiting and the superadmin bootstrap."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import cli as auth_cli
from app.auth.bootstrap import bootstrap_superadmin
from app.db.models.password_token import PasswordToken
from app.db.models.user import User
from app.main import app
from tests.conftest import TestingSessionLocal, make_authenticated_client

PASSWORD = "DefaultPass123"


def _make_staff(email: str, role: str = "superadmin") -> TestClient:
    client = make_authenticated_client(email)
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter_by(email=email).one()
        user.is_platform_admin, user.platform_role = True, role
        db.commit()
    finally:
        db.close()
    return client


def _user(email: str) -> User:
    db = TestingSessionLocal()
    try:
        return db.query(User).filter_by(email=email).one()
    finally:
        db.close()


def _login(email: str, password: str):
    return TestClient(app).post("/auth/login", json={"email": email, "password": password})


@pytest.fixture
def superadmin():
    return _make_staff("root@example.com")


# --- Adding staff -------------------------------------------------------------


def test_new_staff_get_a_setup_link_and_no_password(superadmin):
    body = superadmin.post("/platform/staff", json={"email": "ops@example.com", "platform_role": "billing_ops"}).json()
    assert body["user"]["platform_role"] == "billing_ops" and body["user"]["is_platform_admin"] is True
    token = body["setup_link"]["token"]
    assert body["setup_link"]["purpose"] == "setup"

    # Nothing can sign in to the account until the link is used.
    assert _login("ops@example.com", PASSWORD).status_code == 401

    anon = TestClient(app)
    info = anon.post("/auth/password-token/inspect", json={"token": token}).json()
    assert (info["email"], info["purpose"]) == ("ops@example.com", "setup")
    assert anon.post("/auth/password-token/complete", json={"token": token, "password": "NewStaff123"}).status_code == 204

    login = _login("ops@example.com", "NewStaff123")
    assert login.status_code == 200
    staff = TestClient(app)
    staff.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    assert staff.get("/platform/orgs").status_code == 200

    # Single use.
    again = anon.post("/auth/password-token/complete", json={"token": token, "password": "Another123"})
    assert again.status_code == 422 and "invalid or has expired" in again.text


def test_existing_users_keep_their_password_when_made_staff(superadmin):
    make_authenticated_client("analyst@example.com")
    body = superadmin.post("/platform/staff", json={"email": "Analyst@Example.com", "platform_role": "superadmin"}).json()
    assert body["setup_link"] is None
    assert body["user"]["email"] == "analyst@example.com"
    assert _login("analyst@example.com", PASSWORD).status_code == 200


def test_only_superadmins_manage_staff(superadmin):
    billing = _make_staff("billing@example.com", "billing_ops")
    customer = make_authenticated_client("customer@example.com")
    target = _user("customer@example.com").id
    for client in (billing, customer):
        assert client.post("/platform/staff", json={"email": "x@example.com", "platform_role": "superadmin"}).status_code == 403
        assert client.post(f"/platform/users/{target}/password-link").status_code == 403
        assert client.patch(f"/platform/users/{target}/platform-role", json={"platform_role": "superadmin"}).status_code == 403


def test_signing_up_never_creates_staff(raw_client):
    response = raw_client.post(
        "/auth/register",
        json={"email": "sneaky@example.com", "password": PASSWORD, "is_platform_admin": True, "platform_role": "superadmin"},
    )
    assert response.status_code == 201
    assert _user("sneaky@example.com").is_platform_admin is False


# --- Changing and revoking roles ----------------------------------------------


def test_revoking_staff_ends_console_access_immediately(superadmin):
    staff = _make_staff("leaver@example.com", "billing_ops")
    assert staff.get("/platform/orgs").status_code == 200
    leaver = _user("leaver@example.com").id

    assert superadmin.patch(f"/platform/users/{leaver}/platform-role", json={"platform_role": None}).status_code == 200
    assert staff.get("/platform/orgs").status_code == 403


def test_superadmins_cannot_lock_themselves_or_the_platform_out(superadmin):
    me = _user("root@example.com").id
    own = superadmin.patch(f"/platform/users/{me}/platform-role", json={"platform_role": None})
    assert own.status_code == 409 and "your own" in own.text
    assert superadmin.post(f"/platform/users/{me}/disable").status_code == 409

    second = _make_staff("second@example.com")
    second_id = _user("second@example.com").id
    assert superadmin.patch(f"/platform/users/{second_id}/platform-role", json={"platform_role": "billing_ops"}).status_code == 200
    # root is now the only superadmin; second (billing_ops) can't remove them either.
    assert second.patch(f"/platform/users/{me}/platform-role", json={"platform_role": None}).status_code == 403


def test_billing_ops_cannot_disable_staff(superadmin):
    billing = _make_staff("billing2@example.com", "billing_ops")
    root_id = _user("root@example.com").id
    response = billing.post(f"/platform/users/{root_id}/disable")
    assert response.status_code == 403 and "superadmin" in response.text


# --- Password links -------------------------------------------------------------


def test_reset_link_replaces_a_forgotten_password_and_signs_out_everywhere(superadmin):
    customer = make_authenticated_client("forgetful@example.com")
    old_refresh = _login("forgetful@example.com", PASSWORD).json()["refresh_token"]
    target = _user("forgetful@example.com").id

    link = superadmin.post(f"/platform/users/{target}/password-link").json()
    assert link["purpose"] == "reset"
    anon = TestClient(app)
    assert anon.post("/auth/password-token/complete", json={"token": link["token"], "password": "Remembered9"}).status_code == 204

    assert _login("forgetful@example.com", PASSWORD).status_code == 401
    assert _login("forgetful@example.com", "Remembered9").status_code == 200
    assert anon.post("/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    assert customer is not None


def test_a_new_link_voids_the_previous_one_and_links_expire(superadmin):
    make_authenticated_client("twice@example.com")
    target = _user("twice@example.com").id
    first = superadmin.post(f"/platform/users/{target}/password-link").json()["token"]
    second = superadmin.post(f"/platform/users/{target}/password-link").json()["token"]
    anon = TestClient(app)
    assert anon.post("/auth/password-token/inspect", json={"token": first}).status_code == 422
    assert anon.post("/auth/password-token/inspect", json={"token": second}).status_code == 200

    db = TestingSessionLocal()
    try:
        for row in db.query(PasswordToken).filter(PasswordToken.used_at.is_(None)):
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
    assert anon.post("/auth/password-token/inspect", json={"token": second}).status_code == 422


def test_weak_passwords_are_refused_on_set(superadmin):
    make_authenticated_client("weak@example.com")
    token = superadmin.post(f"/platform/users/{_user('weak@example.com').id}/password-link").json()["token"]
    response = TestClient(app).post("/auth/password-token/complete", json={"token": token, "password": "lettersonly"})
    assert response.status_code == 422 and "digit" in response.text


def test_tokens_are_stored_only_as_hashes(superadmin):
    body = superadmin.post("/platform/staff", json={"email": "hash@example.com", "platform_role": "billing_ops"}).json()
    db = TestingSessionLocal()
    try:
        stored = [row.token_hash for row in db.query(PasswordToken)]
    finally:
        db.close()
    assert body["setup_link"]["token"] not in stored and len(stored[0]) == 64


# --- Change password ------------------------------------------------------------


def test_change_password_keeps_this_session_and_ends_the_others():
    client = make_authenticated_client("changer@example.com")
    this_device = _login("changer@example.com", PASSWORD).json()["refresh_token"]
    other_device = _login("changer@example.com", PASSWORD).json()["refresh_token"]

    wrong = client.post("/auth/change-password", json={"current_password": "nope", "new_password": "Changed123"})
    assert wrong.status_code == 422 and "Current password is incorrect" in wrong.text

    ok = client.post(
        "/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "Changed123", "refresh_token": this_device},
    )
    assert ok.status_code == 204
    anon = TestClient(app)
    assert anon.post("/auth/refresh", json={"refresh_token": this_device}).status_code == 200
    assert anon.post("/auth/refresh", json={"refresh_token": other_device}).status_code == 401
    assert _login("changer@example.com", "Changed123").status_code == 200


# --- Rate limiting and disabled accounts ---------------------------------------


def test_repeated_failed_sign_ins_are_rate_limited():
    make_authenticated_client("target@example.com")
    for _ in range(5):
        assert _login("target@example.com", "WrongPass1").status_code == 401
    blocked = _login("target@example.com", PASSWORD)  # even the right password, for now
    assert blocked.status_code == 429
    assert blocked.json()["retry_after_seconds"] > 0


def test_a_successful_sign_in_clears_the_failure_count():
    make_authenticated_client("oops@example.com")
    for _ in range(4):
        _login("oops@example.com", "WrongPass1")
    assert _login("oops@example.com", PASSWORD).status_code == 200
    for _ in range(4):
        assert _login("oops@example.com", "WrongPass1").status_code == 401


def test_disabling_a_user_takes_effect_on_their_next_request(superadmin):
    victim = make_authenticated_client("disabled@example.com")
    assert victim.get("/portfolio/accounts").status_code == 200
    assert superadmin.post(f"/platform/users/{_user('disabled@example.com').id}/disable").status_code == 200
    assert victim.get("/portfolio/accounts").status_code == 401

    assert superadmin.post(f"/platform/users/{_user('disabled@example.com').id}/enable").status_code == 200
    assert _login("disabled@example.com", PASSWORD).status_code == 200


# --- First superadmin: bootstrap and CLI ---------------------------------------


def test_bootstrap_prints_a_setup_link_never_a_password(monkeypatch, capsys):
    from app.auth import bootstrap

    monkeypatch.setattr(bootstrap.settings, "STOCKNOVA_SUPERADMIN_EMAIL", "first@example.com")
    monkeypatch.setattr(bootstrap.settings, "STOCKNOVA_SUPERADMIN_PASSWORD", "")
    monkeypatch.setattr(bootstrap.settings, "PUBLIC_APP_URL", "https://in.example.com")
    db = TestingSessionLocal()
    try:
        bootstrap_superadmin(db)
    finally:
        db.close()

    out = capsys.readouterr().out
    assert "https://in.example.com/set-password#token=" in out and "password:" not in out.lower().split("within")[0]
    user = _user("first@example.com")
    assert user.platform_role == "superadmin" and _login("first@example.com", PASSWORD).status_code == 401


def test_cli_promotes_and_prints_a_link_without_any_password(monkeypatch):
    make_authenticated_client("existing@example.com")
    monkeypatch.setattr(auth_cli, "SessionLocal", TestingSessionLocal)
    out = auth_cli.superadmin_link("existing@example.com")
    assert "reset link" in out and "/set-password#token=" in out
    assert _user("existing@example.com").platform_role == "superadmin"
    assert _login("existing@example.com", PASSWORD).status_code == 200  # password untouched until the link is used

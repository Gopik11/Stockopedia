import uuid
from datetime import timedelta

import pytest

from app.auth import jwt as jwt_service
from app.auth.security import hash_password, verify_password
from app.core.exceptions import UnauthorizedError


def test_hash_password_never_stores_raw_password():
    password_hash = hash_password("SecurePass123")
    assert password_hash != "SecurePass123"
    assert verify_password("SecurePass123", password_hash) is True
    assert verify_password("WrongPassword1", password_hash) is False


def test_register_creates_user_and_returns_token_pair(raw_client):
    response = raw_client.post("/auth/register", json={"email": "new-user@example.com", "password": "SecurePass123"})

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "new-user@example.com"
    assert "id" in body["user"]
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["token_type"] == "bearer"


def test_register_rejects_duplicate_email(raw_client):
    raw_client.post("/auth/register", json={"email": "dupe@example.com", "password": "SecurePass123"})
    response = raw_client.post("/auth/register", json={"email": "dupe@example.com", "password": "AnotherPass456"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "password,reason",
    [
        ("short1", "too short"),
        ("nodigitshere", "no digit"),
        ("12345678", "no letter"),
    ],
)
def test_register_enforces_minimum_password_rules(raw_client, password, reason):
    response = raw_client.post("/auth/register", json={"email": "weak@example.com", "password": password})
    assert response.status_code == 422, reason


def test_login_with_correct_credentials_returns_tokens(raw_client):
    raw_client.post("/auth/register", json={"email": "login-test@example.com", "password": "SecurePass123"})

    response = raw_client.post("/auth/login", json={"email": "login-test@example.com", "password": "SecurePass123"})

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]


def test_login_with_wrong_password_is_rejected(raw_client):
    raw_client.post("/auth/register", json={"email": "login-test2@example.com", "password": "SecurePass123"})

    response = raw_client.post("/auth/login", json={"email": "login-test2@example.com", "password": "WrongPass456"})

    assert response.status_code == 401


def test_login_with_unknown_email_is_rejected(raw_client):
    response = raw_client.post("/auth/login", json={"email": "nobody@example.com", "password": "SecurePass123"})
    assert response.status_code == 401


def test_refresh_issues_a_new_access_token(raw_client):
    register_response = raw_client.post(
        "/auth/register", json={"email": "refresh-test@example.com", "password": "SecurePass123"}
    )
    refresh_token = register_response.json()["refresh_token"]

    response = raw_client.post("/auth/refresh", json={"refresh_token": refresh_token})

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_refresh_rejects_an_access_token_used_as_refresh_token(raw_client):
    register_response = raw_client.post(
        "/auth/register", json={"email": "wrong-token-type@example.com", "password": "SecurePass123"}
    )
    access_token = register_response.json()["access_token"]

    response = raw_client.post("/auth/refresh", json={"refresh_token": access_token})

    assert response.status_code == 401


def test_jwt_round_trip_encodes_and_decodes_user_id():
    user_id = uuid.uuid4()
    token = jwt_service.create_access_token(user_id)
    decoded = jwt_service.decode_token(token, expected_type="access")
    assert decoded == user_id


def test_jwt_rejects_expired_token(monkeypatch):
    user_id = uuid.uuid4()
    original_create_token = jwt_service._create_token

    def _expired_token(user_id, token_type, expires_delta):
        return original_create_token(user_id, token_type, timedelta(seconds=-1))

    monkeypatch.setattr(jwt_service, "_create_token", _expired_token)
    token = jwt_service.create_access_token(user_id)

    with pytest.raises(UnauthorizedError):
        jwt_service.decode_token(token, expected_type="access")


def test_jwt_rejects_tampered_token():
    user_id = uuid.uuid4()
    token = jwt_service.create_access_token(user_id)
    header, payload, signature = token.split(".")
    # Tamper the signature's first character rather than the token's last: a 32-byte
    # HMAC-SHA256 signature base64url-encodes to 43 characters, and 256 isn't a
    # multiple of 6, so the *last* character only carries 4 real bits (the rest is
    # unused padding) — some substitutions there decode back to the same signature
    # bytes and silently fail to change anything. The first character sits in a
    # fully 6-bit-aligned group, so tampering it reliably changes the decoded bytes.
    tampered_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered = f"{header}.{payload}.{tampered_signature}"

    with pytest.raises(UnauthorizedError):
        jwt_service.decode_token(tampered, expected_type="access")


def test_protected_endpoint_rejects_missing_token(raw_client):
    response = raw_client.get("/portfolio/accounts")
    assert response.status_code == 401


def test_protected_endpoint_rejects_malformed_token(raw_client):
    response = raw_client.get("/portfolio/accounts", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_protected_endpoint_accepts_valid_token(client):
    response = client.get("/portfolio/accounts")
    assert response.status_code == 200


def test_me_endpoint_returns_current_user(raw_client):
    register_response = raw_client.post(
        "/auth/register", json={"email": "me-test@example.com", "password": "SecurePass123"}
    )
    token = register_response.json()["access_token"]

    response = raw_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == "me-test@example.com"


def test_me_endpoint_rejects_unauthenticated_request(raw_client):
    response = raw_client.get("/auth/me")
    assert response.status_code == 401

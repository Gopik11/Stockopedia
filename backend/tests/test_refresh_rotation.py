from app.db.models.refresh_token import RefreshToken


def _register(raw_client, email, password="SecurePass123"):
    return raw_client.post("/auth/register", json={"email": email, "password": password})


def test_refresh_rotates_the_refresh_token(raw_client):
    register_response = _register(raw_client, "rotate-basic@example.com")
    old_refresh = register_response.json()["refresh_token"]

    response = raw_client.post("/auth/refresh", json={"refresh_token": old_refresh})

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["refresh_token"] != old_refresh


def test_new_refresh_token_can_be_used_again(raw_client):
    register_response = _register(raw_client, "rotate-chain@example.com")
    token_1 = register_response.json()["refresh_token"]

    response_1 = raw_client.post("/auth/refresh", json={"refresh_token": token_1})
    token_2 = response_1.json()["refresh_token"]

    response_2 = raw_client.post("/auth/refresh", json={"refresh_token": token_2})

    assert response_2.status_code == 200
    assert response_2.json()["refresh_token"] != token_2


def test_reusing_an_already_rotated_refresh_token_is_rejected(raw_client):
    register_response = _register(raw_client, "rotate-reuse@example.com")
    old_refresh = register_response.json()["refresh_token"]

    first_use = raw_client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert first_use.status_code == 200

    replay = raw_client.post("/auth/refresh", json={"refresh_token": old_refresh})

    assert replay.status_code == 401


def test_reuse_of_a_rotated_token_revokes_the_whole_chain(raw_client, db_session):
    register_response = _register(raw_client, "rotate-cascade@example.com")
    token_1 = register_response.json()["refresh_token"]

    first_use = raw_client.post("/auth/refresh", json={"refresh_token": token_1})
    token_2 = first_use.json()["refresh_token"]

    # Replaying the already-rotated token_1 should look like theft and kill
    # the entire live chain, including the legitimate token_2 that came after it.
    raw_client.post("/auth/refresh", json={"refresh_token": token_1})

    second_use_of_valid_chain = raw_client.post("/auth/refresh", json={"refresh_token": token_2})

    assert second_use_of_valid_chain.status_code == 401


def test_refresh_token_not_recognized_is_rejected(raw_client):
    import uuid

    from app.auth.jwt import create_refresh_token

    unknown_but_validly_signed = create_refresh_token(uuid.uuid4())

    response = raw_client.post("/auth/refresh", json={"refresh_token": unknown_but_validly_signed})

    assert response.status_code == 401


def test_logout_revokes_the_refresh_token(raw_client):
    register_response = _register(raw_client, "logout-basic@example.com")
    refresh_token = register_response.json()["refresh_token"]

    logout_response = raw_client.post("/auth/logout", json={"refresh_token": refresh_token})
    assert logout_response.status_code == 204

    reuse_response = raw_client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert reuse_response.status_code == 401


def test_logout_is_idempotent_for_an_unknown_token(raw_client):
    import uuid

    from app.auth.jwt import create_refresh_token

    token = create_refresh_token(uuid.uuid4())

    response = raw_client.post("/auth/logout", json={"refresh_token": token})

    assert response.status_code == 204


def test_each_login_and_register_persists_a_refresh_token_row(raw_client, db_session):
    register_response = _register(raw_client, "row-count@example.com")

    count = db_session.query(RefreshToken).count()
    assert count == 1

    raw_client.post("/auth/login", json={"email": "row-count@example.com", "password": "SecurePass123"})
    assert db_session.query(RefreshToken).count() == 2

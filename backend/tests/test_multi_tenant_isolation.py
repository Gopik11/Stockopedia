def test_two_users_can_use_the_same_account_name(client, second_client):
    response_a = client.post("/portfolio/accounts", json={"name": "Main"})
    response_b = second_client.post("/portfolio/accounts", json={"name": "Main"})

    assert response_a.status_code == 201
    assert response_b.status_code == 201
    assert response_a.json()["id"] != response_b.json()["id"]


def test_account_list_only_shows_own_accounts(client, second_client):
    client.post("/portfolio/accounts", json={"name": "Alice's Account"})
    second_client.post("/portfolio/accounts", json={"name": "Bob's Account"})

    alice_accounts = client.get("/portfolio/accounts").json()
    bob_accounts = second_client.get("/portfolio/accounts").json()

    # Each client's registration also auto-provisions a "Personal" account.
    assert [a["name"] for a in alice_accounts] == ["Personal", "Alice's Account"]
    assert [a["name"] for a in bob_accounts] == ["Personal", "Bob's Account"]


def test_cannot_read_another_users_account_by_id(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.get(f"/portfolio/accounts/{account_id}")

    assert response.status_code == 404


def test_cannot_update_another_users_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.put(f"/portfolio/accounts/{account_id}", json={"name": "Hijacked"})

    assert response.status_code == 404


def test_cannot_delete_another_users_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.delete(f"/portfolio/accounts/{account_id}")

    assert response.status_code == 404
    assert client.get(f"/portfolio/accounts/{account_id}").status_code == 200


def test_cannot_create_trade_against_another_users_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 10,
            "price": 100.0,
            "fee": 0.0,
            "trade_date": "2026-01-01T00:00:00",
        },
    )

    assert response.status_code == 404


def test_csv_ingestion_rejects_rows_referencing_another_users_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,BUY,10,150.0,1.0,2026-01-05T00:00:00\n"
    )

    response = second_client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["successful"] == 0
    assert body["failed"] == 1
    assert "not found" in body["errors"][0]["error"]


def test_positions_and_trades_listing_scoped_to_own_accounts(client, second_client):
    alice_account = client.post("/portfolio/accounts", json={"name": "Alice"}).json()["id"]
    bob_account = second_client.post("/portfolio/accounts", json={"name": "Bob"}).json()["id"]

    client.post(
        "/portfolio/trades",
        json={
            "account_id": alice_account,
            "symbol": "AAPL",
            "trade_type": "BUY",
            "quantity": 10,
            "price": 100.0,
            "fee": 0.0,
            "trade_date": "2026-01-01T00:00:00",
        },
    )
    second_client.post(
        "/portfolio/trades",
        json={
            "account_id": bob_account,
            "symbol": "MSFT",
            "trade_type": "BUY",
            "quantity": 5,
            "price": 300.0,
            "fee": 0.0,
            "trade_date": "2026-01-01T00:00:00",
        },
    )

    alice_positions = client.get("/portfolio/positions").json()
    bob_positions = second_client.get("/portfolio/positions").json()

    assert [p["instrument"]["symbol"] for p in alice_positions] == ["AAPL"]
    assert [p["instrument"]["symbol"] for p in bob_positions] == ["MSFT"]

    assert second_client.get("/portfolio/positions", params={"account_id": alice_account}).status_code == 404


def test_intelligence_endpoints_reject_cross_user_portfolio_id(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    assert second_client.get("/intelligence/today", params={"portfolio_id": account_id}).status_code == 404
    assert second_client.get("/intelligence/history", params={"portfolio_id": account_id}).status_code == 404
    assert (
        second_client.get("/ai/daily_intelligence", params={"portfolio_id": account_id}).status_code == 404
    )


def test_ai_summary_rejects_cross_user_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.post(f"/ai/summary/{account_id}")

    assert response.status_code == 404


def test_broker_sync_rejects_cross_user_account(client, second_client):
    account_id = client.post("/portfolio/accounts", json={"name": "Private"}).json()["id"]

    response = second_client.post(
        "/broker/sync_positions",
        json={"account_id": account_id, "credentials": {"api_key": "key", "api_secret": "secret"}},
    )

    assert response.status_code == 404

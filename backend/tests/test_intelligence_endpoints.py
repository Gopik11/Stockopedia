from tests.conftest import PRICE_HISTORY_SYMBOLS


def _buy_every_tracked_symbol(client, account_id: int) -> None:
    for symbol in PRICE_HISTORY_SYMBOLS:
        response = client.post(
            "/portfolio/trades",
            json={
                "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
                "quantity": 10, "price": 100.0, "fee": 0.0, "trade_date": "2026-01-01T00:00:00",
            },
        )
        assert response.status_code == 201


def test_run_now_endpoint_with_seeded_history(client, seeded_price_history):
    account_id = client.post("/portfolio/accounts", json={"name": "Run Now Test"}).json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    response = client.post("/intelligence/run_now")

    assert response.status_code == 200
    body = response.json()
    assert body["signals_generated"] == len(PRICE_HISTORY_SYMBOLS)
    assert len(body["signals"]) == len(PRICE_HISTORY_SYMBOLS)


def test_run_now_with_no_history_returns_zero_signals(client):
    client.post("/portfolio/accounts", json={"name": "No History Endpoint Test"})

    response = client.post("/intelligence/run_now")

    assert response.status_code == 200
    assert response.json()["signals_generated"] == 0


def test_run_now_with_positions_but_no_price_history_returns_zero_signals(client):
    account_id = client.post("/portfolio/accounts", json={"name": "No Price History"}).json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    response = client.post("/intelligence/run_now")

    assert response.status_code == 200
    assert response.json()["signals_generated"] == 0


def test_today_and_history_endpoints(client, seeded_price_history):
    account_response = client.post("/portfolio/accounts", json={"name": "Today Test"})
    account_id = account_response.json()["id"]
    _buy_every_tracked_symbol(client, account_id)

    client.post("/intelligence/run_now")

    today_response = client.get("/intelligence/today", params={"portfolio_id": account_id})
    assert today_response.status_code == 200
    assert len(today_response.json()["signals"]) == len(PRICE_HISTORY_SYMBOLS)

    history_response = client.get("/intelligence/history", params={"portfolio_id": account_id})
    assert history_response.status_code == 200
    assert len(history_response.json()["signals"]) == len(PRICE_HISTORY_SYMBOLS)

    scoped_history = client.get(
        "/intelligence/history", params={"portfolio_id": account_id, "asset": PRICE_HISTORY_SYMBOLS[0]}
    )
    assert len(scoped_history.json()["signals"]) == 1


def test_today_with_no_signals_returns_empty(client):
    account_response = client.post("/portfolio/accounts", json={"name": "No Signals Today"})
    account_id = account_response.json()["id"]

    response = client.get("/intelligence/today", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert body["date"] is None
    assert body["signals"] == []


def test_ws_intelligence_sends_snapshot(client):
    with client.websocket_connect(f"/ws/intelligence?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"


def test_ai_daily_intelligence_endpoint(client, seeded_price_history):
    account_response = client.post("/portfolio/accounts", json={"name": "AI Intel Test"})
    account_id = account_response.json()["id"]
    _buy_every_tracked_symbol(client, account_id)
    client.post("/intelligence/run_now")

    response = client.get("/ai/daily_intelligence", params={"portfolio_id": account_id})

    assert response.status_code == 200
    body = response.json()
    assert len(body["top_recommendations"]) >= 1
    assert body["date"] is not None


def test_ai_daily_intelligence_with_no_signals(client):
    account_response = client.post("/portfolio/accounts", json={"name": "No Signals AI"})
    account_id = account_response.json()["id"]

    response = client.get("/ai/daily_intelligence", params={"portfolio_id": account_id})

    assert response.status_code == 200
    assert response.json()["date"] is None

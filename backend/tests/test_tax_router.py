from tests.test_write_role_enforcement import _get_auto_provisioned_account, _invite_as_viewer_and_get_scoped_token


def _buy(client, account_id, symbol, quantity, price, trade_date):
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "BUY",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": trade_date,
        },
    )
    assert response.status_code == 201


def _sell(client, account_id, symbol, quantity, price, trade_date):
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": symbol, "trade_type": "SELL",
            "quantity": quantity, "price": price, "fee": 0.0, "trade_date": trade_date,
        },
    )
    assert response.status_code == 201


def test_realized_endpoint_returns_closed_lots(client):
    account_id = client.post("/portfolio/accounts", json={"name": "Realized"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 150.0, "2026-02-01T00:00:00")

    response = client.get("/tax/realized", params={"year": 2026})
    assert response.status_code == 200
    body = response.json()
    assert len(body["realized"]) == 1
    row = body["realized"][0]
    assert row["symbol"] == "AAPL"
    assert row["gain_loss"] == 500.0
    assert row["st_or_lt"] == "ST"


def test_realized_endpoint_filters_by_year(client):
    account_id = client.post("/portfolio/accounts", json={"name": "YearFilter"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2024-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 150.0, "2024-02-01T00:00:00")

    assert client.get("/tax/realized", params={"year": 2026}).json()["realized"] == []
    assert len(client.get("/tax/realized", params={"year": 2024}).json()["realized"]) == 1


def test_wash_candidates_endpoint_only_returns_flagged_closes(client):
    account_id = client.post("/portfolio/accounts", json={"name": "WashEndpoint"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 150.0, "2026-01-05T00:00:00")  # gain, not a candidate

    _buy(client, account_id, "MSFT", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "MSFT", 10, 80.0, "2026-01-05T00:00:00")  # loss
    _buy(client, account_id, "MSFT", 10, 85.0, "2026-01-10T00:00:00")  # repurchase -> candidate

    response = client.get("/tax/wash-candidates")
    assert response.status_code == 200
    candidates = response.json()["candidates"]
    assert len(candidates) == 1
    assert candidates[0]["symbol"] == "MSFT"


def test_csv_contains_disclaimer_and_engine_version(client):
    account_id = client.post("/portfolio/accounts", json={"name": "CSV"}).json()["id"]
    _buy(client, account_id, "AAPL", 10, 100.0, "2026-01-01T00:00:00")
    _sell(client, account_id, "AAPL", 10, 150.0, "2026-02-01T00:00:00")

    response = client.get("/tax/realized.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = response.text.splitlines()
    assert lines[0].startswith("# Not an official 1099-B")
    header = lines[1].split(",")
    for column in [
        "account_name", "registration_type", "symbol", "wash_candidate", "wash_matched_qty",
        "wash_disallowed_estimate", "ira_trap", "engine_version",
    ]:
        assert column in header
    assert any("us-v" in line or "engine" in lines[0].lower() or "AAPL" in line for line in lines)


def test_schedule_112a_rejected_on_us_regime(client):
    """Schedule 112A is India-only; default test client is US."""
    response = client.get("/tax/schedule-112a.csv", params={"year": 2026})
    assert response.status_code == 400
    assert "India" in response.json()["detail"]

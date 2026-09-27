def test_create_account(client):
    response = client.post(
        "/portfolio/accounts", json={"name": "Main", "broker": "Fidelity", "base_currency": "USD"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Main"


def test_csv_ingestion_creates_positions(client):
    account_response = client.post("/portfolio/accounts", json={"name": "Brokerage"})
    account_id = account_response.json()["id"]

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,BUY,10,150.0,1.0,2026-01-05T00:00:00\n"
        f"{account_id},AAPL,BUY,5,160.0,1.0,2026-02-01T00:00:00\n"
        f"{account_id},MSFT,BUY,3,300.0,0.5,2026-01-10T00:00:00\n"
    )

    response = client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["successful"] == 3
    assert result["failed"] == 0

    positions = client.get("/portfolio/positions", params={"account_id": account_id}).json()
    aapl_position = next(p for p in positions if p["instrument"]["symbol"] == "AAPL")
    assert aapl_position["quantity"] == 15
    assert round(aapl_position["avg_cost"], 2) == round((10 * 150.0 + 5 * 160.0) / 15, 2)


def test_csv_ingestion_accepts_m_d_yyyy_dates(client):
    """Real broker/Excel exports commonly use M/D/YYYY, not ISO — this is the
    exact format that failed 51/51 rows for a real user before this fix."""
    account_response = client.post("/portfolio/accounts", json={"name": "US Date Format"})
    account_id = account_response.json()["id"]

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,BUY,10,150.0,1.0,1/15/2024\n"
        f"{account_id},MSFT,BUY,3,300.0,0.5,2/2/2026\n"
    )

    response = client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["successful"] == 2
    assert result["failed"] == 0


def test_csv_ingestion_reports_a_clear_error_for_an_unparseable_date(client):
    account_response = client.post("/portfolio/accounts", json={"name": "Bad Date"})
    account_id = account_response.json()["id"]

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,BUY,10,150.0,1.0,not-a-date\n"
    )

    response = client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["failed"] == 1
    assert "isn't a recognized date" in result["errors"][0]["error"]


def test_csv_ingestion_reports_a_clear_error_for_a_non_numeric_account_id(client):
    """A real user typed a placeholder-looking label ('trial1') into the
    account_id column instead of the numeric ID — this checks the error tells
    them where to find the real one, not a bare Python ValueError."""
    csv_content = "account_id,symbol,trade_type,quantity,price,fee,trade_date\ntrial1,AAPL,BUY,10,150.0,1.0,2026-01-05\n"

    response = client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["failed"] == 1
    assert "isn't a number" in result["errors"][0]["error"]
    assert "Holdings" in result["errors"][0]["error"]


def test_csv_ingestion_reports_row_errors(client):
    account_response = client.post("/portfolio/accounts", json={"name": "Errors"})
    account_id = account_response.json()["id"]

    csv_content = (
        "account_id,symbol,trade_type,quantity,price,fee,trade_date\n"
        f"{account_id},AAPL,INVALID,10,150.0,1.0,2026-01-05T00:00:00\n"
    )

    response = client.post(
        "/portfolio/ingest/csv",
        files={"file": ("trades.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["failed"] == 1
    assert result["successful"] == 0


def test_sell_more_than_held_is_rejected(client):
    account_response = client.post("/portfolio/accounts", json={"name": "ShortSell"})
    account_id = account_response.json()["id"]

    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id,
            "symbol": "TSLA",
            "trade_type": "SELL",
            "quantity": 5,
            "price": 200.0,
            "fee": 0.0,
            "trade_date": "2026-01-05T00:00:00",
        },
    )
    assert response.status_code == 422

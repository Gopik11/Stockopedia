from datetime import date

from app.live_data.tickers import TICKER_UNIVERSE

SAMPLE_ROWS = [
    {"symbol": "AAPL", "date": date(2026, 9, 11), "open": 149.0, "high": 151.0, "low": 148.0, "close": 150.0, "volume": 1000},
    {"symbol": "AAPL", "date": date(2026, 9, 14), "open": 150.5, "high": 152.0, "low": 149.5, "close": 151.5, "volume": 1200},
]


def test_status_with_no_ingested_data_returns_empty_but_valid_report(client):
    response = client.get("/live_data/status")

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickers"]) == len(TICKER_UNIVERSE)  # the full default TICKER_UNIVERSE, whatever it currently is
    aapl = next(t for t in body["tickers"] if t["symbol"] == "AAPL")
    assert aapl["row_count"] == 0
    assert aapl["is_valid"] is True


def test_run_ingestion_fetches_and_persists_via_the_real_ingest_service(client, monkeypatch):
    monkeypatch.setattr(
        "app.live_data.router.fetch_market_data.fetch_ohlcv",
        lambda symbol, range_="1y": SAMPLE_ROWS if symbol == "AAPL" else [],
    )
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)

    response = client.post("/live_data/run_ingestion", json={"symbols": ["AAPL"]})

    assert response.status_code == 200
    body = response.json()
    aapl = next(t for t in body["tickers"] if t["symbol"] == "AAPL")
    assert aapl["row_count"] == 2
    assert aapl["earliest_date"] == "2026-09-11"
    assert aapl["latest_date"] == "2026-09-14"
    assert aapl["is_valid"] is True

    # Ingested data is real, persisted PriceHistory — a second status call
    # reflects it without re-fetching anything.
    status_response = client.get("/live_data/status")
    aapl_status = next(t for t in status_response.json()["tickers"] if t["symbol"] == "AAPL")
    assert aapl_status["row_count"] == 2


def test_run_ingestion_with_no_symbols_defaults_to_the_full_universe(client, monkeypatch):
    fetched_symbols = []

    def fake_fetch(symbol, range_="1y"):
        fetched_symbols.append(symbol)
        return []

    monkeypatch.setattr("app.live_data.router.fetch_market_data.fetch_ohlcv", fake_fetch)
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)

    response = client.post("/live_data/run_ingestion", json={})

    assert response.status_code == 200
    assert len(fetched_symbols) == len(TICKER_UNIVERSE)


def test_run_ingestion_continues_past_a_fetch_failure(client, monkeypatch):
    from app.core.exceptions import ExternalServiceError

    msft_rows = [{**row, "symbol": "MSFT"} for row in SAMPLE_ROWS]

    def fake_fetch(symbol, range_="1y"):
        if symbol == "AAPL":
            raise ExternalServiceError("Yahoo is down")
        return msft_rows if symbol == "MSFT" else []

    monkeypatch.setattr("app.live_data.router.fetch_market_data.fetch_ohlcv", fake_fetch)
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)

    response = client.post("/live_data/run_ingestion", json={"symbols": ["AAPL", "MSFT"]})

    assert response.status_code == 200
    body = response.json()
    aapl = next(t for t in body["tickers"] if t["symbol"] == "AAPL")
    msft = next(t for t in body["tickers"] if t["symbol"] == "MSFT")
    assert aapl["row_count"] == 0
    assert msft["row_count"] == 2


def test_status_and_run_ingestion_reject_unauthenticated_requests(raw_client):
    assert raw_client.get("/live_data/status").status_code == 401
    assert raw_client.post("/live_data/run_ingestion", json={}).status_code == 401


def test_price_history_is_shared_across_users_not_isolated_per_tenant(client, second_client, monkeypatch):
    """PriceHistory is global market reference data (see router.py's own
    docstring) — unlike every account-scoped resource in this app, it is
    deliberately NOT filtered per user. Two different authenticated users
    ingesting/reading the same symbol see the exact same shared rows."""
    monkeypatch.setattr(
        "app.live_data.router.fetch_market_data.fetch_ohlcv",
        lambda symbol, range_="1y": SAMPLE_ROWS if symbol == "AAPL" else [],
    )
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)

    client.post("/live_data/run_ingestion", json={"symbols": ["AAPL"]})

    alice_status = client.get("/live_data/status").json()
    bob_status = second_client.get("/live_data/status").json()

    alice_aapl = next(t for t in alice_status["tickers"] if t["symbol"] == "AAPL")
    bob_aapl = next(t for t in bob_status["tickers"] if t["symbol"] == "AAPL")
    assert alice_aapl == bob_aapl
    assert alice_aapl["row_count"] == 2

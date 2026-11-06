"""India listings: NSE and BSE as separate instruments, the Indian default
universe, and the free test-only Yahoo NSE/BSE provider."""

from datetime import date

import pytest

from app.core.exceptions import ExternalServiceError
from app.markets.data import YahooIndiaEodProvider, get_provider
from app.markets.data import settings as data_settings
from app.markets.data.yahoo_india import to_yahoo_symbol
from app.markets.listings import INDIA_UNIVERSE, default_universe, split_listing
from app.live_data.tickers import TICKER_UNIVERSE
from app.portfolio import crud


def _row(symbol, day, close):
    return {"symbol": symbol, "date": date(2026, 11, day), "open": close, "high": close, "low": close,
            "close": close, "volume": 100}


def test_listing_symbols_split_by_exchange():
    assert split_listing("NSE:RELIANCE") == ("NSE", "RELIANCE")
    assert split_listing("bse:TCS") == ("BSE", "TCS")
    assert split_listing("AAPL") == (None, "AAPL")
    assert split_listing("BTC-USD") == (None, "BTC-USD")


def test_each_exchange_maps_to_its_own_yahoo_feed():
    assert to_yahoo_symbol("NSE:RELIANCE") == "RELIANCE.NS"
    assert to_yahoo_symbol("BSE:RELIANCE") == "RELIANCE.BO"
    assert to_yahoo_symbol("INFY") == "INFY.NS"  # bare = primary exchange (NSE)
    assert to_yahoo_symbol("NIFTY50") == "^NSEI"


def test_nse_and_bse_prices_are_fetched_and_stored_separately(monkeypatch):
    feeds = {"RELIANCE.NS": [_row("RELIANCE.NS", 4, 1290.5)], "RELIANCE.BO": [_row("RELIANCE.BO", 4, 1290.9)]}
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": feeds[symbol])
    provider = YahooIndiaEodProvider()

    nse = provider.fetch_eod("NSE:RELIANCE")
    bse = provider.fetch_eod("BSE:RELIANCE")

    assert [(r["symbol"], r["close"]) for r in nse] == [("NSE:RELIANCE", 1290.5)]
    assert [(r["symbol"], r["close"]) for r in bse] == [("BSE:RELIANCE", 1290.9)]


def test_free_india_provider_is_opt_in_and_never_in_production(market, monkeypatch):
    market("IN")
    monkeypatch.setattr(data_settings, "EOD_PROVIDER", "")
    with pytest.raises(ExternalServiceError, match="nse_bse_eod"):
        get_provider()  # no silent fallback to free data

    monkeypatch.setattr(data_settings, "EOD_PROVIDER", "yahoo_india")
    monkeypatch.setattr(data_settings, "ENV", "development")
    assert isinstance(get_provider(), YahooIndiaEodProvider)

    monkeypatch.setattr(data_settings, "ENV", "production")
    with pytest.raises(ExternalServiceError, match="testing only"):
        get_provider()


def test_default_universe_follows_the_market(market):
    market("US")
    assert default_universe() == TICKER_UNIVERSE
    market("IN")
    universe = default_universe()
    assert universe == INDIA_UNIVERSE and "NIFTY50" in universe
    assert {"NSE:TCS", "BSE:TCS"} <= set(universe) and "AAPL" not in universe


def test_india_data_validation_lists_nse_bse_listings(client, market):
    market("IN")
    symbols = {t["symbol"] for t in client.get("/live_data/status").json()["tickers"]}
    assert {"NIFTY50", "NSE:RELIANCE", "NSE:TCS", "BSE:TCS"} <= symbols
    assert "AAPL" not in symbols and "SPY" not in symbols


def test_india_ingestion_with_the_test_provider(client, market, monkeypatch):
    market("IN")
    monkeypatch.setattr(data_settings, "EOD_PROVIDER", "yahoo_india")
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)
    feeds = {"RELIANCE.NS": [_row("x", 3, 1280.0), _row("x", 4, 1290.5)], "RELIANCE.BO": [_row("x", 4, 1290.9)]}
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": feeds[symbol])

    response = client.post("/live_data/run_ingestion", json={"symbols": ["NSE:RELIANCE", "BSE:RELIANCE"]})

    rows = {t["symbol"]: t["row_count"] for t in response.json()["tickers"]}
    assert rows == {"NSE:RELIANCE": 2, "BSE:RELIANCE": 1}


def test_listings_are_separate_instruments_tagged_with_their_exchange(db_session, market):
    market("IN")
    nse = crud.get_or_create_instrument(db_session, "NSE:RELIANCE")
    bse = crud.get_or_create_instrument(db_session, "BSE:RELIANCE")
    assert nse.id != bse.id
    assert (nse.exchange, bse.exchange) == ("NSE", "BSE")
    assert nse.currency == "INR"


def test_trades_accept_exchange_prefixed_symbols(client, market):
    market("IN")
    account_id = client.post("/portfolio/accounts", json={"name": "India"}).json()["id"]
    response = client.post(
        "/portfolio/trades",
        json={"account_id": account_id, "symbol": "nse:hdfcbank", "trade_type": "BUY", "quantity": 10,
              "price": 1650.0, "fee": 0, "trade_date": "2026-11-03"},
    )
    assert response.status_code in (200, 201), response.text
    assert response.json()["instrument"]["symbol"] == "NSE:HDFCBANK"
    assert response.json()["instrument"]["exchange"] == "NSE"


def test_india_provider_drops_placeholder_rows_on_exchange_holidays(monkeypatch):
    rows = [
        {"symbol": "TCS.NS", "date": date(2026, 1, 14), "open": 1, "high": 1, "low": 1, "close": 3200.0, "volume": 900},
        {"symbol": "TCS.NS", "date": date(2026, 1, 15), "open": 1, "high": 1, "low": 1, "close": 3200.0, "volume": 0},
        {"symbol": "TCS.NS", "date": date(2026, 1, 16), "open": 1, "high": 1, "low": 1, "close": 3215.0, "volume": 800},
    ]
    monkeypatch.setattr("app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": rows)
    fetched = YahooIndiaEodProvider().fetch_eod("NSE:TCS")
    assert [r["date"] for r in fetched] == [date(2026, 1, 14), date(2026, 1, 16)]


@pytest.mark.parametrize("registration_type", ["joint", "huf", "nri_nre", "nri_nro"])
def test_indian_account_types_are_accepted(client, market, registration_type):
    market("IN")
    response = client.post("/portfolio/accounts", json={"name": f"Demat {registration_type}", "registration_type": registration_type})
    assert response.status_code == 201, response.text
    assert response.json()["registration_type"] == registration_type

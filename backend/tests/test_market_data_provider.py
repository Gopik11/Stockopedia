"""Phase 0 PR 4: the market's EOD provider behind core ingestion, ISIN on
instruments, and currency defaults that follow the market."""

from datetime import date

import pytest

from app.core.exceptions import ExternalServiceError
from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.markets import data as market_data
from app.markets.data import YahooEodProvider, get_provider
from app.portfolio import crud
from app.portfolio.schemas import InstrumentRead

ROWS = [
    {"symbol": "AAPL", "date": date(2026, 11, 2), "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10},
    {"symbol": "AAPL", "date": date(2026, 11, 3), "open": 1.5, "high": 2.5, "low": 1.0, "close": 2.0, "volume": 12},
]


def test_us_uses_yahoo_and_delegates_to_the_existing_fetcher(market, monkeypatch):
    market("US")
    calls = []
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.fetch_ohlcv", lambda symbol, range_="1y": calls.append((symbol, range_)) or ROWS
    )
    provider = get_provider()
    assert isinstance(provider, YahooEodProvider) and provider.name == "yahoo"
    assert provider.fetch_eod("AAPL", range_="6mo") == ROWS
    assert calls == [("AAPL", "6mo")]


def test_india_has_no_provider_until_the_vendor_lands(market):
    market("IN")
    with pytest.raises(ExternalServiceError, match="nse_bse_eod"):
        get_provider()


def test_provider_choice_stays_out_of_the_public_profile(raw_client, market):
    market("IN")
    assert "eod_provider" not in raw_client.get("/market").json()


def test_run_ingestion_goes_through_the_markets_provider(client, market, monkeypatch):
    class FakeProvider:
        name = "fake"
        rate_limit_seconds = 0.0

        def fetch_eod(self, symbol, range_="1y"):
            return ROWS if symbol == "AAPL" else []

    market("US")
    monkeypatch.setitem(market_data.PROVIDERS, "yahoo", FakeProvider)
    monkeypatch.setattr(
        "app.live_data.fetch_market_data.fetch_ohlcv", lambda *a, **k: pytest.fail("bypassed the provider")
    )

    response = client.post("/live_data/run_ingestion", json={"symbols": ["AAPL"]})

    assert response.status_code == 200
    aapl = next(t for t in response.json()["tickers"] if t["symbol"] == "AAPL")
    assert aapl["row_count"] == 2


@pytest.mark.parametrize("code,currency", [("US", "USD"), ("IN", "INR")])
def test_new_accounts_and_instruments_default_to_the_market_currency(client, db_session, market, code, currency):
    market(code)
    created = client.post("/portfolio/accounts", json={"name": f"Default {code}"}).json()
    assert created["base_currency"] == currency

    explicit = client.post("/portfolio/accounts", json={"name": f"Explicit {code}", "base_currency": "EUR"}).json()
    assert explicit["base_currency"] == "EUR"

    assert crud.get_or_create_instrument(db_session, f"NEW{code}").currency == currency


def test_registration_auto_account_uses_the_market_currency(market, db_session):
    from tests.conftest import make_authenticated_client

    market("IN")
    make_authenticated_client("india-signup@example.com")
    account = db_session.query(Account).order_by(Account.id.desc()).first()
    assert account.name == "Personal" and account.base_currency == "INR"


def test_instruments_carry_an_optional_isin(db_session):
    db_session.add(Instrument(symbol="RELIANCE", name="Reliance Industries", isin="INE002A01018", exchange="NSE"))
    db_session.add(Instrument(symbol="MSFT", name="Microsoft"))
    db_session.commit()

    reliance = db_session.query(Instrument).filter_by(isin="INE002A01018").one()
    assert InstrumentRead.model_validate(reliance).isin == "INE002A01018"
    assert db_session.query(Instrument).filter_by(symbol="MSFT").one().isin is None

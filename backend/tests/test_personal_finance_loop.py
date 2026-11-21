"""Priority 1: full OHLCV storage, reliable price fetching, realized P&L
summaries and tax-loss harvesting candidates."""

from datetime import date, timedelta

import pytest

from app.core.exceptions import ExternalServiceError
from app.db.models.price_history import PriceHistory
from app.markets import data as market_data
from app.portfolio import crud
from tests.test_tax_router import _buy, _sell


def _bar(symbol, day, close, volume=50_000):
    return {"symbol": symbol, "date": day, "open": close - 1, "high": close + 2, "low": close - 3, "close": close, "volume": volume}


def _seed_prices(db_session, symbol, closes, volume=50_000, end=None):
    end = end or date.today()
    instrument = crud.get_or_create_instrument(db_session, symbol)
    for i, close in enumerate(closes):
        db_session.add(PriceHistory(
            instrument_id=instrument.id, price_date=end - timedelta(days=len(closes) - 1 - i),
            close_price=close, high_price=close + 1, low_price=close - 1, volume=volume,
        ))
    db_session.commit()


class FlakyProvider:
    name = "flaky"
    rate_limit_seconds = 0.0

    def __init__(self, plan):
        self.plan = plan  # symbol -> list of outcomes ("fail" or rows)
        self.calls = []

    def fetch_eod(self, symbol, range_="1y"):
        self.calls.append(symbol)
        outcome = self.plan[symbol].pop(0)
        if outcome == "fail":
            raise ExternalServiceError(f"timeout fetching {symbol}")
        return outcome


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr("app.live_data.router.time.sleep", lambda seconds: None)


def _use_provider(monkeypatch, provider):
    monkeypatch.setitem(market_data.PROVIDERS, "yahoo", lambda: provider)


# --- OHLCV and reliable fetching -------------------------------------------------


def test_ingestion_stores_full_ohlcv_and_never_blanks_it(client, db_session, market, monkeypatch, no_sleep):
    market("US")
    day = date(2026, 11, 2)
    _use_provider(monkeypatch, FlakyProvider({"AAPL": [[_bar("AAPL", day, 150.0)], [{"symbol": "AAPL", "date": day, "close": 151.0}]]}))

    client.post("/live_data/run_ingestion", json={"symbols": ["AAPL"]})
    row = db_session.query(PriceHistory).one()
    assert (row.open_price, row.high_price, row.low_price, row.close_price, row.volume) == (149.0, 152.0, 147.0, 150.0, 50_000)

    client.post("/live_data/run_ingestion", json={"symbols": ["AAPL"]})  # close-only source
    db_session.refresh(row)
    assert row.close_price == 151.0 and row.high_price == 152.0 and row.volume == 50_000


def test_transient_failures_are_retried_and_real_failures_reported(client, market, monkeypatch, no_sleep):
    market("US")
    day = date(2026, 11, 2)
    provider = FlakyProvider({"AAPL": ["fail", "fail", [_bar("AAPL", day, 150.0)]], "BAD": ["fail", "fail", "fail"], "EMPTY": [[]]})
    _use_provider(monkeypatch, provider)

    results = {r["symbol"]: r for r in client.post("/live_data/run_ingestion", json={"symbols": ["AAPL", "BAD", "EMPTY"]}).json()["results"]}

    assert results["AAPL"] == {"symbol": "AAPL", "rows_fetched": 1, "attempts": 3, "error": None}
    assert results["BAD"]["rows_fetched"] == 0 and results["BAD"]["attempts"] == 3 and "timeout" in results["BAD"]["error"]
    assert results["EMPTY"]["error"] == "The data source returned no prices for this symbol"


def test_only_missing_fetches_just_what_lacks_fresh_prices(client, db_session, market, monkeypatch, no_sleep):
    market("US")
    _seed_prices(db_session, "FRESH", [100.0, 101.0])  # up to today
    _seed_prices(db_session, "STALE", [50.0], end=date.today() - timedelta(days=30))
    provider = FlakyProvider({"STALE": [[]], "NONE": [[]]})
    _use_provider(monkeypatch, provider)

    body = client.post("/live_data/run_ingestion", json={"symbols": ["FRESH", "STALE", "NONE"], "only_missing": True}).json()

    assert sorted(provider.calls) == ["NONE", "STALE"]
    assert sorted(r["symbol"] for r in body["results"]) == ["NONE", "STALE"]


# --- Realized P&L ------------------------------------------------------------------


def _account(client, name):
    return client.post("/portfolio/accounts", json={"name": name}).json()["id"]


def test_realized_summary_by_financial_year_symbol_and_account(client, market):
    market("IN")
    demat, family = _account(client, "Demat"), _account(client, "Family")
    _buy(client, demat, "NSE:TCS", 10, 3000.0, "2025-03-10")
    _sell(client, demat, "NSE:TCS", 4, 3500.0, "2026-03-10")  # STCG +2000, FY 2025-26
    _sell(client, demat, "NSE:TCS", 6, 3600.0, "2026-04-20")  # LTCG +3600, FY 2026-27
    _buy(client, family, "NSE:INFY", 20, 1800.0, "2026-05-04")
    _sell(client, family, "NSE:INFY", 20, 1500.0, "2026-06-01")  # STCL -6000, FY 2026-27

    fy26 = client.get("/tax/realized-summary", params={"year": 2026}).json()
    assert fy26["year_label"] == "FY 2026-27"
    assert (fy26["total"], fy26["short_term"], fy26["long_term"]) == (-2400.0, -6000.0, 3600.0)
    assert [(s["symbol"], s["realized"]) for s in fy26["by_symbol"]] == [("NSE:INFY", -6000.0), ("NSE:TCS", 3600.0)]
    assert {a["account_name"]: a["realized"] for a in fy26["by_account"]} == {"Demat": 3600.0, "Family": -6000.0}

    fy25 = client.get("/tax/realized-summary", params={"year": 2025, "account_id": demat}).json()
    assert (fy25["year_label"], fy25["total"], fy25["short_term"]) == ("FY 2025-26", 2000.0, 2000.0)


def test_realized_summary_defaults_to_the_current_tax_year(client, market):
    market("US")
    body = client.get("/tax/realized-summary").json()
    assert body["year"] == date.today().year and body["total"] == 0 and body["by_symbol"] == []


# --- Tax-loss harvesting -------------------------------------------------------------


def test_harvest_candidates_split_by_term_with_liquidity_and_rules(client, db_session, market):
    market("IN")
    demat = _account(client, "Demat")
    long_ago = (date.today() - timedelta(days=500)).isoformat()
    recent = (date.today() - timedelta(days=40)).isoformat()
    _buy(client, demat, "NSE:INFY", 10, 2000.0, long_ago)  # long-term lot
    _buy(client, demat, "NSE:INFY", 10, 1800.0, recent)  # short-term lot
    _buy(client, demat, "NSE:TCS", 5, 3000.0, recent)  # in profit
    _buy(client, demat, "NSE:THIN", 100, 100.0, recent)  # loss, illiquid
    _buy(client, demat, "NSE:NODATA", 1, 10.0, recent)
    _seed_prices(db_session, "NSE:INFY", [1600.0] * 5)
    _seed_prices(db_session, "NSE:TCS", [3500.0] * 5)
    _seed_prices(db_session, "NSE:THIN", [80.0] * 5, volume=500)

    body = client.get("/tax/harvest-candidates").json()

    by_symbol = {c["symbol"]: c for c in body["candidates"]}
    assert set(by_symbol) == {"NSE:INFY", "NSE:THIN"}
    infy = by_symbol["NSE:INFY"]
    assert (infy["unrealized_loss"], infy["long_term_part"], infy["short_term_part"]) == (-6000.0, -4000.0, -2000.0)
    assert infy["liquidity"] == "ok" and infy["days_held_max"] == 500
    assert by_symbol["NSE:THIN"]["liquidity"] == "low"
    assert body["skipped_no_price"] == ["NSE:NODATA"]
    assert (body["short_term_label"], body["long_term_label"]) == ("STCG", "LTCG")
    assert any("set off" in note for note in body["rule_notes"])
    assert body["candidates"][0]["symbol"] == "NSE:INFY"  # biggest loss first


def test_harvest_threshold_and_us_wash_sale_note(client, db_session, market):
    market("US")
    taxable = _account(client, "Taxable")
    _buy(client, taxable, "SMALL", 100, 100.0, (date.today() - timedelta(days=10)).isoformat())
    _seed_prices(db_session, "SMALL", [99.5] * 3)  # -0.5%

    assert client.get("/tax/harvest-candidates").json()["candidates"] == []
    body = client.get("/tax/harvest-candidates", params={"min_loss_pct": 0.25}).json()
    assert [c["symbol"] for c in body["candidates"]] == ["SMALL"]
    assert any("wash sale" in note for note in body["rule_notes"])

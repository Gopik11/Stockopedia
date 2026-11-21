"""Priority 2: explainable holdings signals, price ranges, attention list and
the per-deployment recommendations switch."""

import math
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.db.models.price_history import PriceHistory
from app.portfolio import crud
from app.portfolio import signals as sig
from tests.test_tax_router import _buy


def _rising(n, start=100.0, step=0.002):
    return [start * (1 + step) ** i for i in range(n)]


def _accelerating_up():
    base = _rising(200)
    return base + [base[-1] * 1.01 ** j for j in range(1, 61)]


def _accelerating_down():
    base = [200 * 0.999 ** i for i in range(200)]
    return base + [base[-1] * 0.985 ** j for j in range(1, 61)]


def _turbulent(n=130):
    closes, price = [], 100.0
    for i in range(n):
        price *= 1.05 if i % 2 else 0.95
        closes.append(price)
    return closes


# --- Pure signals -------------------------------------------------------------------


def test_momentum_states_follow_averages_and_rate_of_change():
    up = sig.momentum(_accelerating_up())
    assert up["state"] == "Strengthening" and "20-day avg" in up["detail"]
    assert sig.momentum(_accelerating_down())["state"] == "Weakening"
    assert sig.momentum(_rising(30)) is None  # not enough history


def test_volatility_bands():
    calm = [100 * (1 + (0.001 if i % 2 else -0.001)) ** 1 * (1.0002 ** i) for i in range(130)]
    assert sig.volatility(calm)["band"] == "Calm"
    turbulent = sig.volatility(_turbulent())
    assert turbulent["band"] == "Turbulent" and turbulent["annualized_pct"] > 40


def test_trend_needs_200_sessions_and_compares_to_the_average():
    assert sig.trend(_rising(150)) is None
    assert sig.trend(_accelerating_up())["above"] is True
    assert sig.trend(_accelerating_down())["above"] is False


def test_atr_range_uses_high_low_and_falls_back_to_closes():
    rows = [SimpleNamespace(close_price=100.0, high_price=102.0, low_price=98.0) for _ in range(20)]
    r = sig.price_range(rows)
    assert r["atr"] == 4.0 and (r["low_1d"], r["high_1d"]) == (96.0, 104.0)
    assert r["low_5d"] == round(100 - 4 * math.sqrt(5), 2) and r["support_20d"] == 98.0 and not r["estimated"]

    closes_only = [SimpleNamespace(close_price=100.0 + (1 if i % 2 else 0), high_price=None, low_price=None) for i in range(20)]
    est = sig.price_range(closes_only)
    assert est["estimated"] is True and est["atr"] == 1.0 and "estimated from closes" in est["detail"]


def test_valuation_context_against_portfolio_median():
    assert sig.valuation(30.0, 20.0)["state"] == "Above portfolio median"
    assert sig.valuation(15.0, 20.0)["state"] == "Below portfolio median"
    assert sig.valuation(21.0, 20.0)["state"] == "In line"
    assert sig.valuation(-5.0, 20.0)["state"] == "No meaningful P/E"
    assert sig.valuation(None, 20.0) is None


def test_recommendation_is_a_transparent_sum():
    strong = {"momentum": {"state": "Strengthening"}, "trend": {"state": "Above 200-day average", "above": True}}
    rec = sig.recommendation(strong, {"state": "Risk-on", "risk_on": True})
    assert rec["label"] == "Buy" and rec["score"] == 3.5
    assert any("Momentum strengthening (+2)" in r for r in rec["reasons"]) and "SEBI" in rec["disclaimer"]

    weak = {"momentum": {"state": "Weakening"}, "trend": {"state": "Below 200-day average", "above": False}, "volatility": {"band": "Turbulent"}}
    rec = sig.recommendation(weak, None)
    assert rec["label"] == "Sell" and rec["confidence"] == "low"
    assert sig.recommendation({"momentum": {"state": "Mixed"}, "trend": {"state": "x", "above": True}}, None)["label"] == "Hold"
    assert sig.recommendation({}, None)["label"] == "Insufficient data"


# --- Endpoint on real holdings ---------------------------------------------------------


def _seed(db_session, symbol, closes, high_low=True):
    instrument = crud.get_or_create_instrument(db_session, symbol)
    end = date.today()
    for i, close in enumerate(closes):
        db_session.add(PriceHistory(
            instrument_id=instrument.id, price_date=end - timedelta(days=len(closes) - 1 - i), close_price=close,
            high_price=close * 1.01 if high_low else None, low_price=close * 0.99 if high_low else None, volume=100_000,
        ))
    db_session.commit()


@pytest.fixture
def holdings(client, db_session, market, monkeypatch):
    market("US")
    monkeypatch.setattr(sig, "fetch_trailing_pe", lambda symbol: {"UPCO": 40.0, "DOWNCO": 10.0}.get(symbol))
    account = client.post("/portfolio/accounts", json={"name": "Signals"}).json()["id"]
    _buy(client, account, "UPCO", 100, 100.0, (date.today() - timedelta(days=300)).isoformat())
    _buy(client, account, "DOWNCO", 10, 200.0, (date.today() - timedelta(days=300)).isoformat())
    _buy(client, account, "NOPRICE", 1, 10.0, (date.today() - timedelta(days=5)).isoformat())
    _seed(db_session, "UPCO", _accelerating_up())
    _seed(db_session, "DOWNCO", _accelerating_down())
    _seed(db_session, "SPY", _accelerating_up())  # the US benchmark
    return account


def test_signals_endpoint_on_real_holdings(client, holdings):
    body = client.get("/portfolio/signals", params={"account_id": holdings}).json()

    assert body["market_regime"]["state"] == "Risk-on" and body["recommendations_enabled"] is False
    by_symbol = {p["symbol"]: p for p in body["positions"]}
    up, down = by_symbol["UPCO"], by_symbol["DOWNCO"]
    assert up["momentum"]["state"] == "Strengthening" and up["trend"]["above"] is True
    assert down["momentum"]["state"] == "Weakening" and down["trend"]["above"] is False
    assert up["range"]["atr"] > 0 and up["range"]["estimated"] is False
    assert up["valuation"]["state"] == "Above portfolio median" and down["valuation"]["state"] == "Below portfolio median"
    assert "recommendation" not in up or up["recommendation"] is None
    assert by_symbol["NOPRICE"]["momentum"] is None

    titles = {(a["symbol"], a["title"]) for a in body["attention"]}
    assert ("NOPRICE", "No price data") in titles
    assert ("UPCO", "High concentration") in titles  # the dominant position by value
    assert ("DOWNCO", "Large drawdown") in titles
    assert body["attention"][0]["severity"] == "high"


def test_recommendations_appear_only_when_the_deployment_enables_them(client, holdings, monkeypatch):
    monkeypatch.setattr(sig.settings, "ENABLE_RECOMMENDATIONS", True)
    body = client.get("/portfolio/signals", params={"account_id": holdings}).json()
    by_symbol = {p["symbol"]: p for p in body["positions"]}
    assert body["recommendations_enabled"] is True and "SEBI" in body["disclaimer"]
    assert by_symbol["UPCO"]["recommendation"]["label"] == "Buy"
    assert by_symbol["DOWNCO"]["recommendation"]["label"] == "Sell"
    assert by_symbol["UPCO"]["recommendation"]["reasons"]


def test_valuation_failures_never_break_signals(client, holdings, monkeypatch):
    def boom(symbol):
        raise RuntimeError("fundamentals down")

    monkeypatch.setattr(sig, "fetch_trailing_pe", boom)
    body = client.get("/portfolio/signals", params={"account_id": holdings})
    assert body.status_code == 200
    assert all(p["valuation"] is None for p in body.json()["positions"])

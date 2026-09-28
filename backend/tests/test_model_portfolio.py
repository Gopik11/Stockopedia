import json
from datetime import date, timedelta

import numpy as np
import pytest

from app.core.exceptions import ExternalServiceError, ValidationAppError
from app.db.models.price_history import PriceHistory
from app.model_portfolio import allocation, narration, screening, service, signals
from app.model_portfolio.schemas import ModelPortfolioRequest
from app.portfolio import crud

DEFAULT_FUNDAMENTALS = {"market_cap": 5_000_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 0.0}


@pytest.fixture(autouse=True)
def default_fundamentals(monkeypatch):
    """`compute_holding_fundamentals` is called for every final holding regardless
    of whether a cap/dividend preference was requested, so every service/router
    end-to-end test would otherwise make a real `yfinance` network call. This
    default (Mid-Cap, no dividend, P/E 20) applies unless a test overrides
    `signals.get_fundamentals` / `screening.get_fundamentals` itself."""

    def fake_get_fundamentals(symbol):
        return {"symbol": symbol.upper(), **DEFAULT_FUNDAMENTALS}

    monkeypatch.setattr(signals, "get_fundamentals", fake_get_fundamentals)
    monkeypatch.setattr(screening, "get_fundamentals", fake_get_fundamentals)


def _seed_symbol(db_session, symbol: str, sector: str | None, days: int = 60, seed: int = 1) -> None:
    instrument = crud.get_or_create_instrument(db_session, symbol)
    instrument.sector = sector
    db_session.commit()

    rng = np.random.default_rng(seed)
    prices = 100 * np.cumprod(1 + rng.normal(0.0004, 0.012, days))
    for i, price in enumerate(prices):
        price_date = date.today() - timedelta(days=days - 1 - i)
        db_session.add(PriceHistory(instrument_id=instrument.id, price_date=price_date, close_price=float(price)))
    db_session.commit()


# --- screening ---


def test_screen_universe_filters_by_preferred_and_avoid_sectors(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Financials", seed=2)
    _seed_symbol(db_session, "CCC", "Technology", seed=3)

    eligible, notes = screening.screen_universe(db_session, preferred_sectors=["Technology"], avoid_sectors=[])
    assert {i.symbol for i in eligible} == {"AAA", "CCC"}
    assert notes == []


def test_screen_universe_excludes_avoided_sector(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Financials", seed=2)

    eligible, _ = screening.screen_universe(db_session, preferred_sectors=[], avoid_sectors=["Financials"])
    assert {i.symbol for i in eligible} == {"AAA"}


def test_screen_universe_excludes_unclassified_and_thin_history(db_session):
    _seed_symbol(db_session, "AAA", "Technology", days=60, seed=1)
    _seed_symbol(db_session, "THIN", "Technology", days=5, seed=2)
    crud.get_or_create_instrument(db_session, "NOSECTOR")  # sector stays None

    eligible, notes = screening.screen_universe(db_session, preferred_sectors=[], avoid_sectors=[])
    symbols = {i.symbol for i in eligible}
    assert symbols == {"AAA"}
    assert any("THIN" in note for note in notes)


def test_screen_universe_falls_back_when_no_preferred_match(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)

    eligible, notes = screening.screen_universe(db_session, preferred_sectors=["Healthcare"], avoid_sectors=[])
    assert {i.symbol for i in eligible} == {"AAA"}
    assert any("No classified instrument matched" in note for note in notes)


def test_screen_universe_filters_by_cap_preference(db_session, monkeypatch):
    _seed_symbol(db_session, "BIG", "Technology", seed=1)
    _seed_symbol(db_session, "MID", "Technology", seed=2)
    _seed_symbol(db_session, "SMALL", "Technology", seed=3)

    fundamentals_by_symbol = {
        "BIG": {"market_cap": 50_000_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 0.0},
        "MID": {"market_cap": 5_000_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 0.0},
        "SMALL": {"market_cap": 500_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 0.0},
    }
    monkeypatch.setattr(
        screening, "get_fundamentals", lambda symbol: {"symbol": symbol, **fundamentals_by_symbol[symbol]}
    )

    eligible, notes = screening.screen_universe(db_session, [], [], cap_preference="blue_chip")
    assert {i.symbol for i in eligible} == {"BIG"}
    assert any("Excluded by market-cap/dividend preference" in note for note in notes)


def test_screen_universe_filters_by_dividend_preference(db_session, monkeypatch):
    _seed_symbol(db_session, "PAYER", "Technology", seed=1)
    _seed_symbol(db_session, "GROWER", "Technology", seed=2)

    fundamentals_by_symbol = {
        "PAYER": {"market_cap": 5_000_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 2.5},
        "GROWER": {"market_cap": 5_000_000_000, "trailing_pe": 20.0, "dividend_yield_pct": 0.0},
    }
    monkeypatch.setattr(
        screening, "get_fundamentals", lambda symbol: {"symbol": symbol, **fundamentals_by_symbol[symbol]}
    )

    eligible, _ = screening.screen_universe(db_session, [], [], dividend_preference="dividend")
    assert {i.symbol for i in eligible} == {"PAYER"}


def test_screen_universe_excludes_symbol_when_fundamentals_unavailable_and_preference_set(db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)

    def raising_get_fundamentals(symbol):
        raise ExternalServiceError("fundamentals unavailable")

    monkeypatch.setattr(screening, "get_fundamentals", raising_get_fundamentals)

    eligible, notes = screening.screen_universe(db_session, [], [], cap_preference="blue_chip")
    assert eligible == []
    assert any("AAA" in note and "BBB" in note for note in notes)


def test_screen_universe_does_not_fetch_fundamentals_when_no_preference_set(db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)

    def unexpected_call(symbol):
        raise AssertionError("get_fundamentals should not be called when cap/dividend preference is 'any'")

    monkeypatch.setattr(screening, "get_fundamentals", unexpected_call)

    eligible, _ = screening.screen_universe(db_session, [], [])
    assert {i.symbol for i in eligible} == {"AAA"}


def test_list_classified_sectors_returns_sorted_distinct(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Financials", seed=2)
    _seed_symbol(db_session, "CCC", "Technology", seed=3)

    assert screening.list_classified_sectors(db_session) == ["Financials", "Technology"]


# --- allocation ---


def test_compute_allocation_weights_sum_to_one(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    _seed_symbol(db_session, "CCC", "Technology", seed=3)

    result = allocation.compute_allocation(db_session, ["AAA", "BBB", "CCC"], "moderate")
    assert pytest.approx(sum(result["weights"].values()), abs=1e-6) == 1.0
    assert result["objective"] == "risk_parity"


def test_compute_allocation_low_risk_falls_back_when_cap_infeasible(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)

    # "low" caps each symbol at 20%, but two symbols can't sum to 1 under that cap —
    # the automatic bound-widening fallback should still produce a valid allocation.
    result = allocation.compute_allocation(db_session, ["AAA", "BBB"], "low")
    assert pytest.approx(sum(result["weights"].values()), abs=1e-6) == 1.0


def test_compute_allocation_requires_two_symbols(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    with pytest.raises(ValidationAppError):
        allocation.compute_allocation(db_session, ["AAA"], "moderate")


# --- signals ---


def test_compute_holding_signals_returns_real_values_for_enough_history(db_session):
    _seed_symbol(db_session, "AAA", "Technology", days=60, seed=1)
    result = signals.compute_holding_signals(db_session, "AAA")

    assert result["momentum_label"] in {"Momentum strengthening", "Momentum weakening", "Momentum neutral"}
    assert result["momentum_probability_up"] is not None
    assert 0.0 <= result["momentum_probability_up"] <= 1.0
    assert result["volatility_annualized"] is not None
    assert result["regime_label"] is not None


def test_compute_holding_signals_degrades_gracefully_for_thin_history(db_session):
    _seed_symbol(db_session, "THIN", "Technology", days=3, seed=1)
    result = signals.compute_holding_signals(db_session, "THIN")

    assert result["momentum_label"] == "Momentum unavailable"
    assert result["momentum_probability_up"] is None
    assert result["regime_label"] is None
    assert result["volatility_annualized"] is not None  # only needs 2 prices


def test_compute_holding_fundamentals_returns_classified_values(monkeypatch):
    monkeypatch.setattr(
        signals,
        "get_fundamentals",
        lambda symbol: {
            "symbol": symbol,
            "market_cap": 50_000_000_000,
            "trailing_pe": 30.0,
            "dividend_yield_pct": 1.2,
        },
    )

    result = signals.compute_holding_fundamentals("AAA")
    assert result["market_cap"] == 50_000_000_000
    assert result["trailing_pe"] == 30.0
    assert result["cap_bucket"] == "Large-Cap/Blue-Chip"
    assert result["dividend_label"] == "Dividend-oriented"


def test_compute_holding_fundamentals_degrades_gracefully_on_failure(monkeypatch):
    def raising_get_fundamentals(symbol):
        raise ExternalServiceError("unavailable")

    monkeypatch.setattr(signals, "get_fundamentals", raising_get_fundamentals)

    result = signals.compute_holding_fundamentals("AAA")
    assert result == {
        "market_cap": None,
        "trailing_pe": None,
        "dividend_yield_pct": None,
        "cap_bucket": None,
        "dividend_label": None,
    }


# --- narration ---


def _sample_holdings():
    return [
        {
            "symbol": "AAA",
            "name": "AAA Corp",
            "sector": "Technology",
            "weight": 0.6,
            "momentum_label": "Momentum strengthening",
            "momentum_probability_up": 0.62,
            "volatility_label": "Volatility moderate",
            "volatility_annualized": 0.22,
            "regime_label": "risk-on",
            "cap_bucket": "Large-Cap/Blue-Chip",
            "dividend_label": "Growth-oriented",
            "trailing_pe": 25.0,
            "valuation_label": "Valuation appears reasonable",
        },
        {
            "symbol": "BBB",
            "name": "BBB Corp",
            "sector": "Technology",
            "weight": 0.4,
            "momentum_label": "Momentum neutral",
            "momentum_probability_up": 0.5,
            "volatility_label": "Volatility calm",
            "volatility_annualized": 0.1,
            "regime_label": "mean-reversion",
            "cap_bucket": "Mid-Cap",
            "dividend_label": "Dividend-oriented",
            "trailing_pe": 15.0,
            "valuation_label": "Valuation appears modest",
        },
    ]


def _sample_profile():
    return {
        "time_horizon": "long",
        "risk_tolerance": "moderate",
        "return_expectation": "balanced",
        "liquidity_tolerance": "medium",
        "preferred_sectors": ["Technology"],
        "avoid_sectors": [],
        "notes": None,
    }


def test_generate_holding_narratives_parses_json(monkeypatch):
    canned = json.dumps(
        [
            {"symbol": "AAA", "why_it_fits": "fits", "trend_volatility_summary": "trend", "allocation_rationale": "rationale"},
            {"symbol": "BBB", "why_it_fits": "fits2", "trend_volatility_summary": "trend2", "allocation_rationale": "rationale2"},
        ]
    )
    monkeypatch.setattr(narration, "call_anthropic", lambda *a, **k: canned)

    result = narration.generate_holding_narratives(_sample_profile(), _sample_holdings())
    assert result["AAA"]["why_it_fits"] == "fits"
    assert result["BBB"]["allocation_rationale"] == "rationale2"


def test_generate_holding_narratives_strips_markdown_fences(monkeypatch):
    canned = "```json\n" + json.dumps(
        [
            {"symbol": "AAA", "why_it_fits": "a", "trend_volatility_summary": "b", "allocation_rationale": "c"},
            {"symbol": "BBB", "why_it_fits": "d", "trend_volatility_summary": "e", "allocation_rationale": "f"},
        ]
    ) + "\n```"
    monkeypatch.setattr(narration, "call_anthropic", lambda *a, **k: canned)

    result = narration.generate_holding_narratives(_sample_profile(), _sample_holdings())
    assert result["AAA"]["why_it_fits"] == "a"


def test_generate_holding_narratives_raises_on_invalid_json(monkeypatch):
    monkeypatch.setattr(narration, "call_anthropic", lambda *a, **k: "not json")
    with pytest.raises(ExternalServiceError):
        narration.generate_holding_narratives(_sample_profile(), _sample_holdings())


def test_generate_holding_narratives_raises_on_missing_symbol(monkeypatch):
    canned = json.dumps(
        [{"symbol": "AAA", "why_it_fits": "a", "trend_volatility_summary": "b", "allocation_rationale": "c"}]
    )
    monkeypatch.setattr(narration, "call_anthropic", lambda *a, **k: canned)
    with pytest.raises(ExternalServiceError):
        narration.generate_holding_narratives(_sample_profile(), _sample_holdings())


# --- service (end-to-end, narration mocked) ---


def _fake_narratives(profile, holdings):
    return {
        h["symbol"]: {
            "why_it_fits": f"{h['symbol']} fits the stated profile.",
            "trend_volatility_summary": f"{h['symbol']} trend/volatility summary.",
            "allocation_rationale": f"{h['symbol']} allocation rationale.",
        }
        for h in holdings
    }


def test_build_model_portfolio_end_to_end(db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    _seed_symbol(db_session, "CCC", "Financials", seed=3)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    request = ModelPortfolioRequest(
        investment_amount=10000,
        contribution_frequency="lump_sum",
        time_horizon="long",
        risk_tolerance="moderate",
        return_expectation="balanced",
        preferred_sectors=["Technology"],
        avoid_sectors=[],
        liquidity_tolerance="medium",
    )
    result = service.build_model_portfolio(db_session, request)

    symbols = {h["symbol"] for h in result["holdings"]}
    assert symbols == {"AAA", "BBB"}
    assert pytest.approx(sum(h["weight"] for h in result["holdings"]), abs=1e-6) == 1.0
    assert pytest.approx(sum(h["allocated_amount"] for h in result["holdings"]), abs=1e-2) == 10000
    assert result["disclaimer"] == service.DISCLAIMER
    assert result["unsupported_preferences"] == [service.UNSUPPORTED_PREFERENCE_NOTE]
    for holding in result["holdings"]:
        assert holding["why_it_fits"]
        assert holding["trend_volatility_summary"]
        assert holding["allocation_rationale"]
        # default_fundamentals fixture gives every symbol identical P/E=20, so each
        # holding's valuation is exactly at the portfolio's own median (ratio 1.0).
        assert holding["cap_bucket"] == "Mid-Cap"
        assert holding["dividend_label"] == "Growth-oriented"
        assert holding["valuation_label"] == "Valuation appears reasonable"


def test_build_model_portfolio_computes_valuation_relative_to_portfolio_median(db_session, monkeypatch):
    _seed_symbol(db_session, "CHEAP", "Technology", seed=1)
    _seed_symbol(db_session, "MID", "Technology", seed=2)
    _seed_symbol(db_session, "PRICEY", "Technology", seed=3)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    pe_by_symbol = {"CHEAP": 8.0, "MID": 20.0, "PRICEY": 40.0}
    monkeypatch.setattr(
        signals,
        "get_fundamentals",
        lambda symbol: {"symbol": symbol, "market_cap": 5_000_000_000, "trailing_pe": pe_by_symbol[symbol], "dividend_yield_pct": 0.0},
    )

    request = ModelPortfolioRequest(
        investment_amount=10000,
        time_horizon="long",
        risk_tolerance="moderate",
        return_expectation="balanced",
        preferred_sectors=["Technology"],
    )
    result = service.build_model_portfolio(db_session, request)
    valuation_by_symbol = {h["symbol"]: h["valuation_label"] for h in result["holdings"]}

    assert valuation_by_symbol["CHEAP"] == "Valuation appears modest"
    assert valuation_by_symbol["MID"] == "Valuation appears reasonable"
    assert valuation_by_symbol["PRICEY"] == "Valuation appears elevated"


def test_build_model_portfolio_raises_with_too_few_eligible_symbols(db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    request = ModelPortfolioRequest(
        investment_amount=10000,
        time_horizon="long",
        risk_tolerance="moderate",
        return_expectation="balanced",
    )
    with pytest.raises(ValidationAppError):
        service.build_model_portfolio(db_session, request)


def test_router_build_end_to_end(client, db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    response = client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
            "preferred_sectors": ["Technology"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["holdings"]) == 2
    assert body["disclaimer"] == service.DISCLAIMER


def test_router_build_with_cap_and_dividend_preference(client, db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    response = client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
            "preferred_sectors": ["Technology"],
            "cap_preference": "mid_cap",
            "dividend_preference": "growth",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["holdings"]) == 2
    for holding in body["holdings"]:
        assert holding["cap_bucket"] == "Mid-Cap"
        assert holding["dividend_label"] == "Growth-oriented"


def test_router_sectors_endpoint(client, db_session):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Financials", seed=2)

    response = client.get("/model_portfolio/sectors")
    assert response.status_code == 200
    assert response.json()["sectors"] == ["Financials", "Technology"]


def test_router_build_requires_auth(raw_client):
    response = raw_client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
        },
    )
    assert response.status_code == 401


def test_get_profile_returns_404_when_none_saved_yet(client):
    response = client.get("/model_portfolio/profile")
    assert response.status_code == 404


def test_build_auto_saves_the_submitted_intake_as_the_org_profile(client, db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
            "preferred_sectors": ["Technology"],
            "notes": "Retirement fund",
        },
    )

    response = client.get("/model_portfolio/profile")
    assert response.status_code == 200
    body = response.json()
    assert body["investment_amount"] == 5000
    assert body["risk_tolerance"] == "high"
    assert body["preferred_sectors"] == ["Technology"]
    assert body["notes"] == "Retirement fund"
    assert body["updated_at"]


def test_building_again_overwrites_the_saved_profile_not_a_second_row(client, db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
            "preferred_sectors": ["Technology"],
        },
    )
    client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 9000,
            "time_horizon": "long",
            "risk_tolerance": "low",
            "return_expectation": "conservative",
            "preferred_sectors": ["Technology"],
        },
    )

    response = client.get("/model_portfolio/profile")
    assert response.status_code == 200
    body = response.json()
    assert body["investment_amount"] == 9000
    assert body["risk_tolerance"] == "low"

    from app.db.models.investor_profile import InvestorProfile
    assert db_session.query(InvestorProfile).count() == 1


def test_profile_is_isolated_per_org(client, second_client, db_session, monkeypatch):
    _seed_symbol(db_session, "AAA", "Technology", seed=1)
    _seed_symbol(db_session, "BBB", "Technology", seed=2)
    monkeypatch.setattr(service.narration, "generate_holding_narratives", _fake_narratives)

    client.post(
        "/model_portfolio/build",
        json={
            "investment_amount": 5000,
            "time_horizon": "medium",
            "risk_tolerance": "high",
            "return_expectation": "aggressive",
            "preferred_sectors": ["Technology"],
        },
    )

    response = second_client.get("/model_portfolio/profile")
    assert response.status_code == 404


def test_get_profile_requires_auth(raw_client):
    response = raw_client.get("/model_portfolio/profile")
    assert response.status_code == 401

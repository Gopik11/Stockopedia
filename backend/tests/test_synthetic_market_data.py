from datetime import date, timedelta

import pytest

from app.core.exceptions import ExternalServiceError
from app.core.config import settings
from app.markets.calendars import CALENDARS
from app.markets.data import get_provider
from app.markets.data.synthetic import (
    calculate_ratios,
    generate_companies,
    generate_corporate_actions,
    generate_prices,
    generate_statements,
)


def test_company_master_is_deterministic_and_uses_non_exchange_symbols():
    first = generate_companies(20, seed=77)
    second = generate_companies(20, seed=77)
    assert first == second
    assert len(first) == 20
    assert len({c["id"] for c in first}) == 20
    assert len({c["symbol"] for c in first}) == 20
    assert all(c["symbol"].startswith("NXQ") for c in first)
    assert all(c["exchange"] == "SIMULATED_NSE_CALENDAR" for c in first)


def test_price_bars_are_positive_and_ohlc_consistent():
    company = generate_companies(20)[0]
    rows = generate_prices(company, date(2025, 1, 1), date(2025, 3, 31))
    assert rows
    for row in rows:
        assert row["low"] > 0
        assert row["high"] >= max(row["open"], row["close"], row["low"])
        assert row["low"] <= min(row["open"], row["close"], row["high"])
        assert row["volume"] > 0
        assert row["adjusted_close"] > 0
    expected_sessions = set(CALENDARS["XNSE"].sessions(date(2025, 1, 1), date(2025, 3, 31)))
    assert {date.fromisoformat(row["date"]) for row in rows} == expected_sessions


def test_annual_and_quarterly_flow_statements_reconcile():
    company = generate_companies(20)[0]
    statements = generate_statements(company)
    assert len(statements["annual"]) == 5
    assert len(statements["quarterly"]) == 20
    flow_fields = ("revenue", "operating_expenses", "ebitda", "depreciation",
                   "ebit", "interest_expense", "profit_before_tax", "tax_expense",
                   "net_profit", "operating_cash_flow", "investing_cash_flow",
                   "financing_cash_flow", "capital_expenditure", "free_cash_flow")
    for annual in statements["annual"]:
        quarters = [q for q in statements["quarterly"] if q["year"] == annual["year"]]
        for field in flow_fields:
            assert sum(q[field] for q in quarters) == pytest.approx(annual[field], abs=.03)
        assert annual["total_assets"] == pytest.approx(annual["total_liabilities"] + annual["equity"], abs=.02)
        assert annual["current_assets"] + annual["non_current_assets"] == pytest.approx(annual["total_assets"], abs=.02)


def test_ratios_derive_from_financial_inputs_and_handle_bad_denominators():
    ratios = calculate_ratios({
        "revenue": 1000, "net_profit": 100, "eps": 10, "equity": 500,
        "debt": 100, "current_assets": 200, "current_liabilities": 100,
        "total_liabilities": 300, "ebit": 150, "ebitda": 200, "free_cash_flow": 80,
    }, market_price=100)
    assert ratios["pe"] == pytest.approx(10)
    assert ratios["roe"] == pytest.approx(.2)
    assert ratios["debt_equity"] == pytest.approx(.2)
    assert ratios["current_ratio"] == pytest.approx(2)
    invalid = calculate_ratios({"revenue": 0, "net_profit": -1, "eps": -1,
        "equity": 0, "debt": 2, "current_assets": 1, "current_liabilities": 0,
        "ebit": 1, "ebitda": 1, "free_cash_flow": 1}, 100)
    assert invalid["pe"] is None
    assert invalid["pb"] is None
    assert invalid["roe"] is None
    assert invalid["current_ratio"] is None


def test_pilot_contains_required_edge_case_scenarios():
    scenarios = {c["scenario"] for c in generate_companies(20)}
    assert {"profitable", "high_growth", "distressed", "negative_earnings",
            "high_debt", "declining_revenue", "negative_operating_cashflow",
            "dividend_payer", "stock_split", "incomplete_disclosure",
            "newly_listed", "inactive"}.issubset(scenarios)


def test_corporate_actions_include_dividend_and_split_examples():
    companies = generate_companies(20)
    sessions = [date(2025, 1, 1) + timedelta(days=i) for i in range(200)]
    action_sets = [generate_corporate_actions(c, sessions) for c in companies]
    kinds = {a["action_type"] for actions in action_sets for a in actions}
    assert "cash_dividend" in kinds
    assert "stock_split" in kinds
    assert "bonus_issue" in kinds
    assert "rights_issue" in kinds
    assert "symbol_change" in kinds


def test_synthetic_provider_requires_explicit_opt_in(market, monkeypatch):
    market("IN")
    monkeypatch.setattr(settings, "EOD_PROVIDER", "synthetic")
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", False)
    with pytest.raises(ExternalServiceError, match="SYNTHETIC_DATA_ENABLED"):
        get_provider()


def test_synthetic_provider_returns_normalized_eod_rows(market, monkeypatch):
    market("IN")
    monkeypatch.setattr(settings, "EOD_PROVIDER", "synthetic")
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    rows = get_provider().fetch_eod("NXQ001", "1mo")
    assert rows
    assert all(row["symbol"] == "NXQ001" and isinstance(row["date"], date) for row in rows)
    assert get_provider().fetch_eod("NOT-A-SYNTHETIC-TICKER", "1mo") == []


def test_split_adjustment_is_consistent_with_raw_prices():
    company = generate_companies(20)[8]
    start, end = date(2025, 1, 1), date(2025, 12, 31)
    rows = generate_prices(company, start, end)
    actions = generate_corporate_actions(company, [date.fromisoformat(row["date"]) for row in rows])
    split_day = date.fromisoformat(next(a["effective_date"] for a in actions if a["action_type"] == "stock_split"))
    before = next(row for row in rows if date.fromisoformat(row["date"]) < split_day)
    after = next(row for row in rows if date.fromisoformat(row["date"]) >= split_day)
    assert before["adjusted_close"] == pytest.approx(before["close"])
    assert after["adjusted_close"] == pytest.approx(after["close"] * 2, rel=1e-3)


def test_high_debt_and_negative_earnings_are_financially_represented():
    companies = generate_companies(20)
    high_debt = generate_statements(companies[4])["annual"][-1]
    negative = generate_statements(companies[3])["annual"][-1]
    assert high_debt["debt"] / high_debt["equity"] > 2
    assert negative["net_profit"] < 0
    assert negative["net_profit"] == pytest.approx(negative["profit_before_tax"] - negative["tax_expense"], abs=.02)


def test_synthetic_provider_is_blocked_in_production(market, monkeypatch):
    market("IN")
    monkeypatch.setattr(settings, "EOD_PROVIDER", "synthetic")
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "production")
    with pytest.raises(ExternalServiceError, match="disabled in production"):
        get_provider()


def test_incomplete_disclosure_produces_missing_values_not_fabricated_ratios():
    company = generate_companies(20)[9]
    statements = generate_statements(company)
    latest, previous = statements["annual"][-1], statements["annual"][-2]
    assert latest["disclosure_complete"] is False
    assert latest["cash"] is None and latest["debt"] is None
    ratios = calculate_ratios(latest, 100, previous)
    assert ratios["debt_equity"] is None
    assert ratios["roce"] is None

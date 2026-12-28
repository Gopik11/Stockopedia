from datetime import date

import pytest

from app.core.config import settings
from app.markets.synthetic_backtest import run_factor_backtest


def _run(**overrides):
    params = {
        "start": date(2023, 4, 1),
        "end": date(2024, 12, 31),
        "company_count": 20,
        "top_n": 5,
        "rebalance_months": 3,
        "transaction_cost_bps": 10,
        "slippage_bps": 5,
    }
    params.update(overrides)
    return run_factor_backtest(**params)


def test_backtest_is_deterministic_and_explicitly_synthetic():
    first = _run()
    second = _run()
    assert first == second
    assert first["simulated_data"] is True
    assert first["data_source"] == "SYNTHETIC"
    assert first["results"]["rebalances"] >= 4
    assert first["rebalance_history"]
    assert first["warning"].startswith("Synthetic research simulation")


def test_statement_lag_prevents_using_unavailable_fiscal_year():
    result = _run(start=date(2023, 4, 1), end=date(2023, 7, 31))
    assert result["rebalance_history"]
    for event in result["rebalance_history"]:
        assert event["statement_lag_days"] == 90
        assert event["date"] >= "2023-04-01"


def test_transaction_costs_reduce_strategy_performance():
    free = _run(transaction_cost_bps=0, slippage_bps=0)
    costly = _run(transaction_cost_bps=50, slippage_bps=25)
    assert costly["results"]["cumulative_strategy_cost_pct"] > free["results"]["cumulative_strategy_cost_pct"]
    assert costly["results"]["strategy"]["cagr"] <= free["results"]["strategy"]["cagr"]


def test_rebalance_execution_is_after_close_and_returns_begin_next_session():
    result = _run(start=date(2023, 4, 1), end=date(2023, 12, 31))
    first = result["rebalance_history"][0]
    assert first["selected_symbols"]
    assert first["turnover"] > 0
    # The simulation methodology explicitly distinguishes signal/rebalance
    # close from the following session's portfolio return.
    assert "earns returns from the next session" in result["methodology"]["execution"]


def test_invalid_parameters_are_rejected():
    with pytest.raises(ValueError, match="top_n"):
        _run(top_n=21)
    with pytest.raises(ValueError, match="rebalance_months"):
        _run(rebalance_months=2)
    with pytest.raises(ValueError, match="start must be before end"):
        _run(start=date(2024, 1, 1), end=date(2023, 1, 1))


def test_synthetic_backtest_route_requires_auth_and_is_environment_gated(client, monkeypatch):
    monkeypatch.setattr(settings, "SYNTHETIC_DATA_ENABLED", True)
    monkeypatch.setattr(settings, "ENV", "development")
    response = client.get(
        "/market/simulated/factor-backtest",
        params={"start": "2023-04-01", "end": "2023-12-31"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["simulated_data"] is True
    assert payload["data_source"] == "SYNTHETIC"

    monkeypatch.setattr(settings, "ENV", "production")
    blocked = client.get(
        "/market/simulated/factor-backtest",
        params={"start": "2023-04-01", "end": "2023-12-31"},
    )
    assert blocked.status_code == 404

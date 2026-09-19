import pytest

from app.optimization.rebalance import RebalancingEngine


def test_no_change_produces_no_trades():
    engine = RebalancingEngine()

    plan = engine.compute_plan({"AAPL": 0.5, "MSFT": 0.5}, {"AAPL": 0.5, "MSFT": 0.5}, portfolio_value=10000)

    assert plan["trades"] == []
    assert plan["turnover"] == pytest.approx(0.0)
    assert plan["estimated_cost"] == pytest.approx(0.0)


def test_full_reallocation_produces_buy_and_sell_trades_with_correct_turnover():
    engine = RebalancingEngine()

    plan = engine.compute_plan({"AAPL": 1.0}, {"MSFT": 1.0}, portfolio_value=10000)

    assert len(plan["trades"]) == 2
    sell = next(t for t in plan["trades"] if t["asset"] == "AAPL")
    buy = next(t for t in plan["trades"] if t["asset"] == "MSFT")
    assert sell["action"] == "SELL"
    assert sell["delta_weight"] == pytest.approx(-1.0)
    assert sell["trade_value"] == pytest.approx(-10000)
    assert buy["action"] == "BUY"
    assert buy["delta_weight"] == pytest.approx(1.0)
    assert buy["trade_value"] == pytest.approx(10000)
    # Full reallocation of the entire portfolio is one unit of turnover, not two.
    assert plan["turnover"] == pytest.approx(1.0)


def test_estimated_cost_scales_with_turnover_and_cost_bps():
    engine = RebalancingEngine()

    plan = engine.compute_plan({"AAPL": 1.0}, {"MSFT": 1.0}, portfolio_value=10000, cost_bps=10.0)

    # turnover=1.0, portfolio_value=10000, 10 bps => 10000 * 1.0 * 0.0010 = 10.0
    assert plan["estimated_cost"] == pytest.approx(10.0)
    assert plan["cost_bps_assumption"] == 10.0


def test_partial_rebalance_only_lists_changed_assets():
    engine = RebalancingEngine()

    plan = engine.compute_plan(
        {"AAPL": 0.5, "MSFT": 0.3, "GOOGL": 0.2}, {"AAPL": 0.5, "MSFT": 0.4, "GOOGL": 0.1}, portfolio_value=1000
    )

    assets_traded = {trade["asset"] for trade in plan["trades"]}
    assert assets_traded == {"MSFT", "GOOGL"}
    assert plan["turnover"] == pytest.approx(0.1)  # (0.1 + 0.1) / 2


def test_new_position_and_full_exit_both_produce_a_trade():
    engine = RebalancingEngine()

    plan = engine.compute_plan({"AAPL": 1.0}, {"AAPL": 0.5, "MSFT": 0.5}, portfolio_value=2000)

    assets_traded = {trade["asset"]: trade for trade in plan["trades"]}
    assert assets_traded["MSFT"]["action"] == "BUY"
    assert assets_traded["MSFT"]["current_weight"] == 0.0
    assert assets_traded["AAPL"]["action"] == "SELL"
    assert assets_traded["AAPL"]["target_weight"] == 0.5


def test_default_cost_bps_is_used_when_not_specified():
    engine = RebalancingEngine()

    plan = engine.compute_plan({"AAPL": 1.0}, {"MSFT": 1.0}, portfolio_value=10000)

    assert plan["cost_bps_assumption"] == RebalancingEngine.DEFAULT_COST_BPS

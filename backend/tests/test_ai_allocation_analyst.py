from app.optimization.ai_allocation_analyst import generate_allocation_analysis

FULL_RESULT = {
    "method": "mean_variance",
    "optimal_weights": {"AAPL": 0.6, "MSFT": 0.4},
    "current_weights": {"AAPL": 0.5, "MSFT": 0.5},
    "risk_metrics": {
        "expected_return": 0.09, "expected_volatility": 0.18, "sharpe_ratio": 0.5,
        "expected_drawdown": -0.12, "worst_case_drawdown_95pct": -0.25, "risk_target": 0.2, "risk_target_met": True,
    },
    "factor_exposures": {"market": 1.15},
    "alpha_scores": {"AAPL": 0.42, "MSFT": 0.1},
    "regime_context": "risk-on",
    "regime_adjustment": "'risk-on' regime detected; risk aversion reduced to 0.5x to favor expected-return capture.",
    "factor_adjustment": "Net market beta targeted at 1.00; achieved 1.15.",
    "notes": [],
    "rebalance": {
        "trades": [
            {"asset": "AAPL", "current_weight": 0.5, "target_weight": 0.6, "delta_weight": 0.1, "action": "BUY", "trade_value": 100.0},
            {"asset": "MSFT", "current_weight": 0.5, "target_weight": 0.4, "delta_weight": -0.1, "action": "SELL", "trade_value": -100.0},
        ],
        "turnover": 0.1, "estimated_cost": 0.5, "cost_bps_assumption": 5.0, "portfolio_value": 1000.0,
    },
}


def test_generate_allocation_analysis_with_no_result_returns_placeholder():
    result = generate_allocation_analysis({})

    assert "POST /optimization/run" in result["allocation_rationale"]
    assert result["top_recommended_adjustments"] == []


def test_generate_allocation_analysis_reports_rationale_and_risk():
    result = generate_allocation_analysis(FULL_RESULT)

    assert "mean-variance" in result["allocation_rationale"]
    assert "2 asset(s)" in result["allocation_rationale"]
    assert "AAPL" in result["allocation_rationale"]  # top alpha asset mention
    assert "9.00%" in result["allocation_rationale"]
    assert "was met" in result["risk_commentary"]
    assert "0.50" in result["risk_commentary"]  # sharpe ratio


def test_generate_allocation_analysis_reports_factor_and_regime_commentary():
    result = generate_allocation_analysis(FULL_RESULT)

    assert "1.15" in result["factor_commentary"]
    assert "Net market beta targeted" in result["factor_commentary"]
    assert "risk-on" in result["regime_alignment"]
    assert "risk aversion reduced" in result["regime_alignment"]


def test_generate_allocation_analysis_ranks_top_adjustments_by_magnitude():
    result = generate_allocation_analysis(FULL_RESULT)

    assert len(result["top_recommended_adjustments"]) == 2
    assert any("BUY AAPL" in item for item in result["top_recommended_adjustments"])
    assert any("SELL MSFT" in item for item in result["top_recommended_adjustments"])


def test_generate_allocation_analysis_with_no_trades_notes_no_rebalancing():
    result = generate_allocation_analysis(
        {**FULL_RESULT, "rebalance": {"trades": [], "turnover": 0.0, "estimated_cost": 0.0, "cost_bps_assumption": 5.0, "portfolio_value": 1000.0}}
    )

    assert result["top_recommended_adjustments"] == ["No material rebalancing trades recommended."]


def test_generate_allocation_analysis_handles_missing_factor_and_regime_data():
    result = generate_allocation_analysis(
        {**FULL_RESULT, "factor_exposures": {}, "regime_context": None, "regime_adjustment": None}
    )

    assert "No factor exposure data" in result["factor_commentary"]
    assert "No regime context" in result["regime_alignment"]

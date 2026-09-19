from app.reports.ai_weekly_analyst import generate_weekly_analysis

EMPTY_REPORT = {
    "summary": {
        "total_return": None, "previous_week_return": None, "volatility_forecast_avg": None,
        "volatility_change": None, "dominant_regime": None, "alpha_score_avg": None, "alpha_score_change": None,
    },
    "contributors": {"top": [], "bottom": []},
    "signal_performance": {"hit_rate": None, "alpha": None, "ml_precision": None, "ml_recall": None, "sample_size": 0},
    "risk_and_regime": {
        "regime_history": [], "regime_transitions": [], "stress_events": 0, "correlation_spike_events": 0,
        "expected_drawdown_avg": None, "expected_drawdown_change": None,
    },
    "factor_drift": {"average_drift_score": None, "drift_by_asset": {}},
    "alpha_rankings": [],
}


def test_generate_weekly_analysis_with_empty_report_does_not_crash():
    result = generate_weekly_analysis(EMPTY_REPORT)

    assert "Not enough price history" in result["narrative_summary"]
    assert result["recommended_actions"] == ["No material changes recommended this week."]
    assert len(result["top_three_this_week"]) >= 1


def test_generate_weekly_analysis_reports_gain_and_top_contributor():
    report = {
        **EMPTY_REPORT,
        "summary": {**EMPTY_REPORT["summary"], "total_return": 0.03, "dominant_regime": "risk-on", "volatility_change": 0.03},
        "contributors": {"top": [{"asset": "AAPL", "contribution": 0.02}], "bottom": [{"asset": "MSFT", "contribution": -0.015}]},
        "signal_performance": {**EMPTY_REPORT["signal_performance"], "hit_rate": 0.7, "sample_size": 10},
    }

    result = generate_weekly_analysis(report)

    assert "gained 3.00%" in result["narrative_summary"]
    assert "AAPL" in result["narrative_summary"]
    assert "MSFT" in result["narrative_summary"]
    assert any("Volatility is climbing" in action for action in result["recommended_actions"])
    assert any("MSFT" in action for action in result["recommended_actions"])


def test_generate_weekly_analysis_reports_loss():
    report = {**EMPTY_REPORT, "summary": {**EMPTY_REPORT["summary"], "total_return": -0.02}}

    result = generate_weekly_analysis(report)

    assert "lost 2.00%" in result["narrative_summary"]


def test_generate_weekly_analysis_flags_low_hit_rate():
    report = {
        **EMPTY_REPORT,
        "signal_performance": {**EMPTY_REPORT["signal_performance"], "hit_rate": 0.2, "sample_size": 5},
    }

    result = generate_weekly_analysis(report)

    assert any("below 40%" in action for action in result["recommended_actions"])


def test_generate_weekly_analysis_flags_stress_events():
    report = {
        **EMPTY_REPORT,
        "risk_and_regime": {**EMPTY_REPORT["risk_and_regime"], "stress_events": 3, "correlation_spike_events": 1},
    }

    result = generate_weekly_analysis(report)

    assert any("stress event" in action for action in result["recommended_actions"])
    assert "3 stress event(s)" in result["risk_commentary"]


def test_generate_weekly_analysis_includes_regime_transition_and_tier_1_assets():
    report = {
        **EMPTY_REPORT,
        "summary": {**EMPTY_REPORT["summary"], "dominant_regime": "risk-off"},
        "risk_and_regime": {
            **EMPTY_REPORT["risk_and_regime"],
            "regime_transitions": [{"date": "2026-01-08", "from": "risk-on", "to": "risk-off"}],
        },
        "alpha_rankings": [{"asset": "AAPL", "tier": "Tier 1 (High Alpha)"}],
    }

    result = generate_weekly_analysis(report)

    assert "risk-on to risk-off" in result["narrative_summary"]
    assert "1 regime transition(s)" in result["regime_outlook"]
    assert "AAPL" in result["top_three_this_week"][-1] or any("AAPL" in item for item in result["top_three_this_week"])

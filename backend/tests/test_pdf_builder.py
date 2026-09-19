from app.reports.pdf_builder import generate_weekly_report_pdf

EMPTY_REPORT = {
    "week_start": "2026-01-05",
    "week_end": "2026-01-11",
    "summary": {
        "total_return": None, "previous_week_return": None, "volatility_forecast_avg": None,
        "volatility_change": None, "dominant_regime": None, "alpha_score_avg": None, "alpha_score_change": None,
    },
    "contributors": {"top": [], "bottom": []},
    "signal_performance": {"hit_rate": None, "alpha": None, "ml_precision": None, "ml_recall": None, "sample_size": 0},
    "risk_and_regime": {
        "regime_transitions": [], "stress_events": 0, "correlation_spike_events": 0,
        "expected_drawdown_avg": None, "expected_drawdown_change": None,
    },
    "factor_drift": {"average_drift_score": None, "drift_by_asset": {}},
    "ai_analysis": {"narrative_summary": "No material activity to report this week.", "top_three_this_week": [], "recommended_actions": []},
}

FULL_REPORT = {
    "week_start": "2026-02-02",
    "week_end": "2026-02-08",
    "summary": {
        "total_return": 0.034, "previous_week_return": -0.01, "volatility_forecast_avg": 0.22,
        "volatility_change": 0.02, "dominant_regime": "risk-on", "alpha_score_avg": 0.41, "alpha_score_change": 0.05,
    },
    "contributors": {
        "top": [{"asset": "AAPL", "contribution": 0.02}, {"asset": "GOOGL", "contribution": 0.01}],
        "bottom": [{"asset": "MSFT", "contribution": -0.015}],
    },
    "signal_performance": {"hit_rate": 0.65, "alpha": 0.02, "ml_precision": 0.7, "ml_recall": 0.55, "sample_size": 14},
    "risk_and_regime": {
        "regime_transitions": [{"date": "2026-02-05", "from": "risk-on", "to": "risk-off"}],
        "stress_events": 2, "correlation_spike_events": 1,
        "expected_drawdown_avg": -0.06, "expected_drawdown_change": 0.01,
    },
    "factor_drift": {"average_drift_score": 0.12, "drift_by_asset": {"AAPL": 0.1, "MSFT": 0.14}},
    "ai_analysis": {
        "narrative_summary": "Portfolio gained 3.40% over the week.",
        "top_three_this_week": ["Portfolio +3.40% for the week.", "AAPL was the top contributor."],
        "recommended_actions": ["Review MSFT, the week's weakest contributor."],
    },
}


def test_generate_weekly_report_pdf_with_empty_report_produces_valid_pdf():
    pdf_bytes = generate_weekly_report_pdf(EMPTY_REPORT)

    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes[:4] == b"%PDF"
    assert len(pdf_bytes) > 200


def test_generate_weekly_report_pdf_with_full_report_produces_larger_valid_pdf():
    pdf_bytes = generate_weekly_report_pdf(FULL_REPORT)

    assert pdf_bytes[:4] == b"%PDF"
    empty_size = len(generate_weekly_report_pdf(EMPTY_REPORT))
    assert len(pdf_bytes) > empty_size

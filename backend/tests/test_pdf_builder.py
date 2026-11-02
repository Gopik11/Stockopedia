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


def test_report_with_non_latin1_text_renders_instead_of_crashing():
    # Regression: ai_weekly_analyst's own sentences contain an em dash, which
    # fpdf2's built-in Helvetica cannot encode; every weekly report from
    # 2026-10-11 failed with FPDFUnicodeEncodingException.
    import copy

    report = copy.deepcopy(FULL_REPORT)
    report["ai_analysis"]["narrative_summary"] = "Volatility is climbing — consider reviewing position sizing."
    report["ai_analysis"]["top_three_this_week"] = ["“Risk-off” regime → defensive", "Café ≤ 5% … \U0001F4C8"]
    report["summary"]["dominant_regime"] = "risk‑off �"
    report["contributors"]["top"] = [{"asset": "BRK–B", "contribution": 0.01}]

    pdf_bytes = generate_weekly_report_pdf(report)
    assert pdf_bytes[:4] == b"%PDF"


def test_pdf_safe_maps_typography_and_keeps_latin1():
    from app.reports.pdf_builder import _pdf_safe

    assert _pdf_safe("a — b – c") == "a - b - c"
    assert _pdf_safe("‘x’ “y” …") == "'x' \"y\" ..."
    assert _pdf_safe("• up → ≥ 1") == "- up -> >= 1"
    assert _pdf_safe("Café £ ° ±") == "Café £ ° ±"  # Latin-1 survives
    assert _pdf_safe("chart \U0001F4C8") == "chart ?"  # anything else degrades to "?"
    _pdf_safe("x").encode("latin-1")

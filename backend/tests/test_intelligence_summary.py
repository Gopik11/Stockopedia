from datetime import date

from app.db.models.signal import Signal
from app.intelligence.summary import generate_daily_intelligence_summary


def _make_signal(**overrides) -> Signal:
    defaults = dict(
        portfolio_id=1,
        asset="AAPL",
        date=date(2026, 1, 1),
        regime="risk-on",
        forward_volatility=0.2,
        expected_drawdown=-0.1,
        ml_prob_up=0.6,
        factor_drift={"market": {"drift_score": 0.5}},
        actionable_insights=["Hold current positioning"],
    )
    defaults.update(overrides)
    return Signal(**defaults)


def test_summary_with_no_signals():
    result = generate_daily_intelligence_summary([])
    assert result["date"] is None
    assert result["top_recommendations"] == []


def test_summary_aggregates_regime_and_risk():
    signals = [_make_signal(asset="AAPL"), _make_signal(asset="MSFT", regime="risk-on")]
    result = generate_daily_intelligence_summary(signals)
    assert "risk-on" in result["regime_summary"]
    assert "20.0%" in result["volatility_outlook"]


def test_summary_flags_factor_drift():
    signals = [_make_signal(factor_drift={"market": {"drift_score": 2.0}})]
    result = generate_daily_intelligence_summary(signals)
    assert "1 asset" in result["factor_drift_summary"]


def test_summary_no_drift_when_scores_low():
    signals = [_make_signal(factor_drift={"market": {"drift_score": 0.1}})]
    result = generate_daily_intelligence_summary(signals)
    assert result["factor_drift_summary"] == "No significant factor drift detected."


def test_summary_deduplicates_recommendations():
    signals = [
        _make_signal(actionable_insights=["Reduce tech exposure"]),
        _make_signal(asset="MSFT", actionable_insights=["Reduce tech exposure", "Add hedges"]),
    ]
    result = generate_daily_intelligence_summary(signals)
    assert result["top_recommendations"].count("Reduce tech exposure") == 1
    assert "Add hedges" in result["top_recommendations"]

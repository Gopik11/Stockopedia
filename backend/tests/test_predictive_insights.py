from app.predictive.insights import generate_predictive_insights
from app.predictive.schemas import (
    BetaDriftWarningInput,
    CorrelationSpikeWarningInput,
    PredictiveInsightsRequest,
)


def test_no_signals_yields_fallback_message():
    result = generate_predictive_insights(PredictiveInsightsRequest())
    assert result["insights"] == ["No material predictive signals at this time — maintain current positioning."]


def test_volatility_spike_produces_insight():
    payload = PredictiveInsightsRequest(volatility_spike_warning=True, volatility_spike_message="2x median")
    result = generate_predictive_insights(payload)
    assert any("Volatility spike" in i for i in result["insights"])


def test_each_regime_label_produces_its_own_action():
    for label in ["risk-off", "risk-on", "momentum", "mean-reversion", "rate-shock", "liquidity-crisis"]:
        payload = PredictiveInsightsRequest(regime_label=label)
        result = generate_predictive_insights(payload)
        assert len(result["insights"]) == 1
        assert label.split("-")[0] in result["insights"][0].lower() or "regime" in result["insights"][0].lower()


def test_beta_drift_and_correlation_spike_warnings_produce_insights():
    payload = PredictiveInsightsRequest(
        beta_drift_warnings=[BetaDriftWarningInput(symbol="AAPL", factor="market", drift_score=2.0)],
        correlation_spike_warnings=[CorrelationSpikeWarningInput(symbol_a="AAPL", symbol_b="MSFT")],
    )
    result = generate_predictive_insights(payload)
    assert any("AAPL" in i and "market" in i for i in result["insights"])
    assert any("AAPL/MSFT" in i for i in result["insights"])


def test_high_probability_down_produces_defensive_insight():
    payload = PredictiveInsightsRequest(probability_down=0.75)
    result = generate_predictive_insights(payload)
    assert any("75%" in i for i in result["insights"])


def test_expected_drawdown_and_concentration_produce_insights():
    payload = PredictiveInsightsRequest(
        expected_drawdown=-0.20, concentrated_symbol="AAPL", concentrated_weight=0.35
    )
    result = generate_predictive_insights(payload)
    assert any("low-volatility" in i for i in result["insights"])
    assert any("reduce AAPL exposure" in i for i in result["insights"])

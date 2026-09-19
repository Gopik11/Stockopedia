from datetime import datetime, timezone

REGIME_ACTIONS = {
    "risk-off": "Regime classified as risk-off — reduce equity exposure and rotate toward defensive/low-volatility assets.",
    "risk-on": "Regime classified as risk-on — current exposure levels are broadly supported; watch for over-concentration.",
    "momentum": "Momentum regime detected — trends may continue, but tighten stop-losses in case of a reversal.",
    "mean-reversion": "Mean-reversion regime detected — consider fading recent extreme moves rather than chasing them.",
    "rate-shock": "Rate-shock conditions detected — review duration and rate-sensitive positions immediately.",
    "liquidity-crisis": "Liquidity-crisis conditions detected — prioritize capital preservation and reduce illiquid or leveraged exposure.",
}


def generate_predictive_insights(payload) -> dict:
    insights: list[str] = []

    if payload.volatility_spike_warning:
        suffix = f" ({payload.volatility_spike_message})" if payload.volatility_spike_message else ""
        insights.append(
            f"Volatility spike detected{suffix} — consider trimming high-beta positions or adding hedges."
        )

    if payload.regime_label and payload.regime_label in REGIME_ACTIONS:
        insights.append(REGIME_ACTIONS[payload.regime_label])

    for drift in payload.beta_drift_warnings:
        insights.append(
            f"{drift.symbol} beta to {drift.factor} is drifting (score {drift.drift_score:.2f}) — "
            "consider rebalancing exposure to keep factor risk in line with target."
        )

    for spike in payload.correlation_spike_warnings:
        insights.append(
            f"{spike.symbol_a}/{spike.symbol_b} correlation is trending toward a spike — "
            "diversification benefit between these positions may erode; consider reducing combined weight."
        )

    if payload.probability_down is not None and payload.probability_down > 0.6:
        insights.append(
            f"Short-term model gives {payload.probability_down:.0%} probability of a down move — "
            "consider reducing size or adding downside protection."
        )
    elif payload.probability_up is not None and payload.probability_up > 0.6:
        insights.append(
            f"Short-term model gives {payload.probability_up:.0%} probability of an up move — "
            "current positioning is supported by the short-term signal."
        )

    if payload.expected_drawdown is not None and payload.expected_drawdown < -0.15:
        insights.append(
            f"Forward simulation implies an expected drawdown of {payload.expected_drawdown:.1%} over the horizon — "
            "shift 2-3% into low-volatility assets or cash to reduce forward risk."
        )

    if payload.concentrated_symbol is not None and payload.concentrated_weight is not None:
        reduction = max(min(payload.concentrated_weight - 0.20, 0.10), 0.01)
        insights.append(
            f"{payload.concentrated_symbol} exposure is concentrated at {payload.concentrated_weight:.0%} — "
            f"reduce {payload.concentrated_symbol} exposure by {reduction:.0%} to improve diversification."
        )

    if not insights:
        insights.append("No material predictive signals at this time — maintain current positioning.")

    return {"insights": insights, "generated_at": datetime.now(timezone.utc)}

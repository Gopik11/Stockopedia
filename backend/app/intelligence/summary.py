from collections import Counter

from app.db.models.signal import Signal


def generate_daily_intelligence_summary(signals: list[Signal]) -> dict:
    if not signals:
        return {
            "date": None,
            "regime_summary": "No signals available yet — run the daily pipeline first.",
            "volatility_outlook": "N/A",
            "factor_drift_summary": "N/A",
            "ml_signal_summary": "N/A",
            "forward_risk_summary": "N/A",
            "top_recommendations": [],
        }

    regimes = Counter(s.regime for s in signals if s.regime)
    dominant_regime = regimes.most_common(1)[0][0] if regimes else "unknown"

    avg_forward_vol = sum(s.forward_volatility or 0.0 for s in signals) / len(signals)
    avg_expected_drawdown = sum(s.expected_drawdown or 0.0 for s in signals) / len(signals)
    avg_prob_up = sum(s.ml_prob_up if s.ml_prob_up is not None else 0.5 for s in signals) / len(signals)

    drifting = [
        s
        for s in signals
        if s.factor_drift and any(factor.get("drift_score", 0) > 1.5 for factor in s.factor_drift.values())
    ]

    all_insights: list[str] = []
    for signal in signals:
        if signal.actionable_insights:
            all_insights.extend(signal.actionable_insights)
    top_recommendations = list(dict.fromkeys(all_insights))[:3]

    return {
        "date": signals[0].date,
        "regime_summary": f"Dominant regime across {len(signals)} tracked asset(s): {dominant_regime}.",
        "volatility_outlook": f"Average forward volatility is {avg_forward_vol:.1%}.",
        "factor_drift_summary": (
            f"{len(drifting)} asset(s) showing significant factor drift."
            if drifting
            else "No significant factor drift detected."
        ),
        "ml_signal_summary": f"Average short-term up-probability across tracked assets: {avg_prob_up:.0%}.",
        "forward_risk_summary": f"Average expected drawdown over the forecast horizon: {avg_expected_drawdown:.1%}.",
        "top_recommendations": top_recommendations or ["No material recommendations at this time."],
    }

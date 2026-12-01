from typing import Any

from app.ai.grounded_narrator import narrate
from app.markets.gating import market_allows


def _build_rule_based_analysis(report: dict[str, Any]) -> dict[str, Any]:
    """Deterministic weekly analysis — source of truth for structured fields."""
    summary = report.get("summary", {})
    contributors = report.get("contributors", {})
    signal_performance = report.get("signal_performance", {})
    risk_and_regime = report.get("risk_and_regime", {})
    alpha_rankings = report.get("alpha_rankings", [])

    total_return = summary.get("total_return")
    dominant_regime = summary.get("dominant_regime")
    volatility_change = summary.get("volatility_change")

    key_insights: list[str] = []

    if total_return is not None:
        direction = "gained" if total_return >= 0 else "lost"
        key_insights.append(f"Portfolio {direction} {abs(total_return):.2%} over the week.")
    else:
        key_insights.append("Not enough price history yet to compute this week's portfolio return.")

    if dominant_regime:
        key_insights.append(f"Dominant market regime this week: {dominant_regime}.")

    if volatility_change is not None:
        direction = "rose" if volatility_change > 0 else "fell"
        key_insights.append(f"Forecast volatility {direction} {abs(volatility_change):.1%} vs. last week.")

    top_contributors = contributors.get("top", [])
    if top_contributors:
        best = top_contributors[0]
        key_insights.append(f"Top contributor: {best['asset']} ({best['contribution']:+.2%}).")

    bottom_contributors = contributors.get("bottom", [])
    if bottom_contributors:
        worst = bottom_contributors[0]
        key_insights.append(f"Weakest contributor: {worst['asset']} ({worst['contribution']:+.2%}).")

    if signal_performance.get("hit_rate") is not None:
        key_insights.append(f"Signal hit rate this week: {signal_performance['hit_rate']:.0%}.")

    regime_transitions = risk_and_regime.get("regime_transitions", [])
    if regime_transitions:
        transition = regime_transitions[0]
        key_insights.append(
            f"Regime shifted from {transition['from']} to {transition['to']} on {transition['date']}."
        )

    recommended_actions: list[str] = []
    if volatility_change is not None and volatility_change > 0.02:
        recommended_actions.append(
            "Volatility is climbing — consider reviewing position sizing on the most volatile holdings."
        )
    if bottom_contributors and bottom_contributors[0]["contribution"] < -0.01:
        recommended_actions.append(f"Review {bottom_contributors[0]['asset']}, the week's weakest contributor.")
    if risk_and_regime.get("stress_events", 0) > 0:
        recommended_actions.append(
            f"{risk_and_regime['stress_events']} stress event(s) flagged this week — "
            "revisit hedges if concentration is high."
        )
    if signal_performance.get("hit_rate") is not None and signal_performance["hit_rate"] < 0.4:
        recommended_actions.append(
            "Signal hit rate is below 40% this week — weight signals with caution until accuracy recovers."
        )
    if not recommended_actions:
        recommended_actions.append("No material changes recommended this week.")
    if not market_allows("research"):
        # Suggested actions are recommendation-like; a market without research
        # (India, until a SEBI path exists) gets the descriptive review only.
        recommended_actions = []

    high_tier_assets = [entry["asset"] for entry in alpha_rankings if entry.get("tier") == "Tier 1 (High Alpha)"]

    regime_outlook = (
        f"Portfolio spent the week predominantly in a '{dominant_regime}' regime."
        if dominant_regime
        else "Not enough signal history yet to characterize this week's regime."
    )
    if regime_transitions:
        regime_outlook += f" {len(regime_transitions)} regime transition(s) were observed."

    risk_commentary_parts: list[str] = []
    if risk_and_regime.get("expected_drawdown_avg") is not None:
        risk_commentary_parts.append(
            f"Average expected drawdown this week: {risk_and_regime['expected_drawdown_avg']:.1%}."
        )
    if risk_and_regime.get("stress_events"):
        risk_commentary_parts.append(
            f"{risk_and_regime['stress_events']} stress event(s) and "
            f"{risk_and_regime.get('correlation_spike_events', 0)} correlation spike(s) flagged."
        )
    else:
        risk_commentary_parts.append("No significant stress or correlation-spike events this week.")
    risk_commentary = " ".join(risk_commentary_parts)

    top_three: list[str] = []
    if total_return is not None:
        top_three.append(f"Portfolio {'+' if total_return >= 0 else ''}{total_return:.2%} for the week.")
    if top_contributors:
        top_three.append(f"{top_contributors[0]['asset']} was the top contributor.")
    if high_tier_assets:
        top_three.append(f"{', '.join(high_tier_assets[:3])} remain Tier 1 (high alpha) signal(s).")
    elif signal_performance.get("hit_rate") is not None:
        top_three.append(f"Signal hit rate stood at {signal_performance['hit_rate']:.0%} this week.")
    if len(top_three) < 3:
        top_three.append(regime_outlook)
    top_three = top_three[:3]

    narrative_summary = " ".join(key_insights) if key_insights else "No material activity to report this week."

    return {
        "narrative_summary": narrative_summary,
        "key_insights": key_insights,
        "recommended_actions": recommended_actions,
        "regime_outlook": regime_outlook,
        "risk_commentary": risk_commentary,
        "top_three_this_week": top_three,
    }


def generate_weekly_analysis(report: dict[str, Any]) -> dict[str, Any]:
    """Weekly analysis with optional grounded LLM narrative.

    Structured fields (key_insights, recommended_actions, regime_outlook,
    risk_commentary, top_three_this_week) always come from the deterministic
    builder so tests and downstream consumers stay stable. Only
    `narrative_summary` may be rewritten by the LLM when a key is configured.
    """
    result = _build_rule_based_analysis(report)
    fallback_narrative = result["narrative_summary"]

    summary = report.get("summary", {})
    contributors = report.get("contributors", {})
    signal_performance = report.get("signal_performance", {})
    risk_and_regime = report.get("risk_and_regime", {})

    facts = {
        "total_return": summary.get("total_return"),
        "dominant_regime": summary.get("dominant_regime"),
        "volatility_change": summary.get("volatility_change"),
        "top_contributors": contributors.get("top", [])[:3],
        "bottom_contributors": contributors.get("bottom", [])[:3],
        "signal_hit_rate": signal_performance.get("hit_rate"),
        "regime_transitions": risk_and_regime.get("regime_transitions", [])[:3],
        "stress_events": risk_and_regime.get("stress_events", 0),
        "correlation_spike_events": risk_and_regime.get("correlation_spike_events", 0),
        "expected_drawdown_avg": risk_and_regime.get("expected_drawdown_avg"),
        "key_insights": result["key_insights"],
        "regime_outlook": result["regime_outlook"],
        "risk_commentary": result["risk_commentary"],
    }

    result["narrative_summary"] = narrate(
        facts=facts,
        task=(
            "Write a cohesive 4-7 sentence weekly portfolio narrative for an individual investor. "
            "Weave together return, regime, notable contributors/detractors, and risk observations. "
            "Do not add recommendations or suggested actions — those are handled separately."
        ),
        fallback=fallback_narrative,
        max_tokens=450,
    )
    return result

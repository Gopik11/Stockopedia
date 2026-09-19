from typing import Any


def _fmt_pct(value: float | None) -> str:
    return f"{value:.2%}" if value is not None else "N/A"


def generate_allocation_analysis(result: dict[str, Any]) -> dict[str, Any]:
    """Rule-based, in the same style as `performance.ai_alpha_analyst.generate_alpha_analysis`
    and `reports.ai_weekly_analyst.generate_weekly_analysis` — no LLM call, a
    deterministic text builder over an already-computed optimization result
    (`OptimizationRepository.to_read()`'s shape), isolated behind this one
    function so a real LLM call can replace it later without touching
    `app/ai/router.py`."""
    optimal_weights = result.get("optimal_weights", {})
    risk_metrics = result.get("risk_metrics", {})
    factor_exposures = result.get("factor_exposures", {})
    alpha_scores = result.get("alpha_scores", {})
    regime_context = result.get("regime_context")
    regime_adjustment = result.get("regime_adjustment")
    factor_adjustment = result.get("factor_adjustment")
    method = result.get("method", "mean_variance")
    rebalance = result.get("rebalance", {})
    trades = rebalance.get("trades", [])
    notes = result.get("notes", [])

    if not optimal_weights:
        return {
            "allocation_rationale": "No optimization has been run yet — call POST /optimization/run first.",
            "risk_commentary": "N/A",
            "factor_commentary": "N/A",
            "regime_alignment": "N/A",
            "top_recommended_adjustments": [],
        }

    allocation_rationale = (
        f"The {method.replace('_', '-')} optimizer allocated across {len(optimal_weights)} asset(s) "
        f"with an expected annualized return of {_fmt_pct(risk_metrics.get('expected_return'))} "
        f"and volatility of {_fmt_pct(risk_metrics.get('expected_volatility'))}."
    )
    if notes:
        allocation_rationale += " " + " ".join(notes)

    risk_commentary_parts = []
    if risk_metrics.get("expected_drawdown") is not None:
        risk_commentary_parts.append(f"Expected drawdown: {_fmt_pct(risk_metrics['expected_drawdown'])}.")
    if risk_metrics.get("sharpe_ratio") is not None:
        risk_commentary_parts.append(f"Sharpe ratio: {risk_metrics['sharpe_ratio']:.2f}.")
    if risk_metrics.get("risk_target") is not None:
        met = risk_metrics.get("risk_target_met")
        risk_commentary_parts.append(
            f"Risk target of {_fmt_pct(risk_metrics['risk_target'])} "
            + ("was met." if met else "could not be met without relaxing other constraints.")
        )
    risk_commentary = " ".join(risk_commentary_parts) if risk_commentary_parts else "No risk metrics available."

    market_beta = factor_exposures.get("market")
    if market_beta is not None:
        factor_commentary = f"Portfolio net market beta is {market_beta:.2f}."
        if factor_adjustment:
            factor_commentary += f" {factor_adjustment}"
    else:
        factor_commentary = "No factor exposure data available for the optimized assets yet."

    if regime_context:
        regime_alignment = f"Optimization reflects a '{regime_context}' regime."
        if regime_adjustment:
            regime_alignment += f" {regime_adjustment}"
    else:
        regime_alignment = "No regime context available yet."

    top_trades = sorted(trades, key=lambda trade: abs(trade["delta_weight"]), reverse=True)[:3]
    top_recommended_adjustments = [
        f"{trade['action']} {trade['asset']} ({trade['delta_weight']:+.1%} weight change)" for trade in top_trades
    ]
    if not top_recommended_adjustments:
        top_recommended_adjustments = ["No material rebalancing trades recommended."]

    top_alpha_assets = sorted(
        ((symbol, score) for symbol, score in alpha_scores.items() if score is not None),
        key=lambda item: item[1],
        reverse=True,
    )[:3]
    if top_alpha_assets:
        allocation_rationale += (
            " Highest-alpha assets in this allocation: "
            + ", ".join(f"{symbol} ({score:.2f})" for symbol, score in top_alpha_assets)
            + "."
        )

    return {
        "allocation_rationale": allocation_rationale,
        "risk_commentary": risk_commentary,
        "factor_commentary": factor_commentary,
        "regime_alignment": regime_alignment,
        "top_recommended_adjustments": top_recommended_adjustments,
    }

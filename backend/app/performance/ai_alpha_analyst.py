import uuid

from sqlalchemy.orm import Session

from app.performance import alpha_engine
from app.performance import metrics as metrics_module
from app.performance.alpha_engine import TIER_1, TIER_3
from app.performance.repository import PerformanceRepository


def _empty_analysis() -> dict:
    return {
        "date": None,
        "strongest_signals": [],
        "weakest_signals": [],
        "regime_performance": {},
        "volatility_forecast_bias": "No evaluated signals yet — run the evaluation pipeline first.",
        "factor_drift_summary": "N/A",
        "ml_signal_summary": "N/A",
        "top_alpha_contributors": [],
        "narrative": "No evaluated signals yet — run the evaluation pipeline first.",
    }


def generate_alpha_analysis(db: Session, user_id: uuid.UUID, portfolio_id: int) -> dict:
    """Rule-based, in the same style as `ai.service.generate_summary` and
    `intelligence.summary.generate_daily_intelligence_summary` — no LLM call, a
    deterministic text builder over already-computed performance/metrics/alpha
    data, isolated behind this one function so a real LLM call can replace it later
    without touching `app/ai/router.py`."""
    repository = PerformanceRepository(db)
    performance_rows = repository.get_history(portfolio_id, user_id, limit=500)

    if not performance_rows:
        return _empty_analysis()

    rankings = alpha_engine.rank_signals(db, user_id, portfolio_id)
    strongest = [entry["asset"] for entry in rankings if entry["tier"] == TIER_1][:3]
    if not strongest and rankings:
        strongest = [rankings[0]["asset"]]
    weakest = [entry["asset"] for entry in reversed(rankings) if entry["tier"] == TIER_3][:3]

    regime_hits: dict[str, list[float]] = {}
    for perf in performance_rows:
        if perf.realized_regime and perf.hit_rate is not None:
            regime_hits.setdefault(perf.realized_regime, []).append(perf.hit_rate)
    regime_performance = {regime: float(sum(hits) / len(hits)) for regime, hits in regime_hits.items()}

    assets = sorted({perf.asset for perf in performance_rows})
    per_asset_metrics = {
        asset: metrics_module.compute_rolling_metrics(db, user_id, portfolio_id, asset) for asset in assets
    }

    maes = [m["mae"] for m in per_asset_metrics.values() if m["mae"] is not None]
    volatility_forecast_bias = (
        f"Average volatility forecast error across {len(maes)} asset(s) is {sum(maes) / len(maes):.1%}."
        if maes
        else "Not enough evaluated data yet to assess volatility forecast bias."
    )

    precisions = [m["ml_precision"] for m in per_asset_metrics.values() if m["ml_precision"] is not None]
    recalls = [m["ml_recall"] for m in per_asset_metrics.values() if m["ml_recall"] is not None]
    ml_signal_summary = (
        f"ML signals average {sum(precisions) / len(precisions):.0%} precision and "
        f"{sum(recalls) / len(recalls):.0%} recall across {len(precisions)} asset(s)."
        if precisions and recalls
        else "Not enough evaluated ML signals yet to compute precision/recall."
    )

    drift_errors = [m["factor_drift_error"] for m in per_asset_metrics.values() if m["factor_drift_error"] is not None]
    factor_drift_summary = (
        f"Average factor-drift tracking error is {sum(drift_errors) / len(drift_errors):.3f} "
        f"across {len(drift_errors)} asset(s)."
        if drift_errors
        else "Not enough evaluated data yet to assess factor drift accuracy."
    )

    contributor_totals: dict[str, float] = {}
    for perf in performance_rows:
        if perf.alpha_contribution is not None:
            contributor_totals[perf.asset] = contributor_totals.get(perf.asset, 0.0) + perf.alpha_contribution
    top_contributors = sorted(contributor_totals, key=lambda asset: contributor_totals[asset], reverse=True)[:3]

    narrative = " ".join(
        [
            f"Strongest signals: {', '.join(strongest) if strongest else 'none identified yet'}.",
            f"Weakest signals: {', '.join(weakest) if weakest else 'none identified yet'}.",
            volatility_forecast_bias,
            ml_signal_summary,
            factor_drift_summary,
        ]
    )

    return {
        "date": performance_rows[0].date,
        "strongest_signals": strongest,
        "weakest_signals": weakest,
        "regime_performance": regime_performance,
        "volatility_forecast_bias": volatility_forecast_bias,
        "factor_drift_summary": factor_drift_summary,
        "ml_signal_summary": ml_signal_summary,
        "top_alpha_contributors": top_contributors,
        "narrative": narrative,
    }

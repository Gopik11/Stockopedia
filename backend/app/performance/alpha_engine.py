import uuid

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.signal_performance import SignalPerformance
from app.performance import metrics as metrics_module

# Heuristic cutoffs, not fitted thresholds — adjust as real evaluated history
# accumulates. Documented the same way the predictive layer's regime classifier
# documents its own thresholds.
TIER_1_THRESHOLD = 0.6
TIER_2_THRESHOLD = 0.3

TIER_1 = "Tier 1 (High Alpha)"
TIER_2 = "Tier 2 (Medium Alpha)"
TIER_3 = "Tier 3 (Low Alpha)"


def _tier_for_score(score: float | None) -> str:
    if score is None:
        return TIER_3
    if score >= TIER_1_THRESHOLD:
        return TIER_1
    if score >= TIER_2_THRESHOLD:
        return TIER_2
    return TIER_3


def _alpha_for_horizon(
    hit_rate_horizon: float | None, directional_accuracy: float | None, sharpe_contribution: float | None
) -> float | None:
    if hit_rate_horizon is None or directional_accuracy is None or sharpe_contribution is None:
        return None
    return hit_rate_horizon * directional_accuracy * max(sharpe_contribution, 0.0)


def _alpha_1d_for_subset(subset: list[metrics_module.Row]) -> float | None:
    hit_rate = metrics_module.directional_hit_rate(subset, "horizon_return_1d", "ml_prob_up")
    directional_accuracy = metrics_module.directional_hit_rate(subset, "horizon_return_1d", "trend_direction")
    alpha_series = [perf.alpha_contribution for perf, _ in subset if perf.alpha_contribution is not None]
    sharpe_contribution = None
    if len(alpha_series) > 1:
        sharpe_contribution = float(np.mean(alpha_series) / (np.std(alpha_series, ddof=1) + metrics_module.EPSILON))
    elif len(alpha_series) == 1:
        sharpe_contribution = float(np.sign(alpha_series[0]))
    return _alpha_for_horizon(hit_rate, directional_accuracy, sharpe_contribution)


def compute_alpha_score(
    db: Session, user_id: uuid.UUID, portfolio_id: int, asset: str, lookback_days: int = 90
) -> dict:
    """alpha_score = hit_rate * directional_accuracy * sharpe_contribution, computed
    once per horizon (1d/3d/7d) from `metrics.compute_rolling_metrics`. `alpha_trend`
    compares that same 1-day formula between the older and newer halves of the
    lookback window — a simple, honestly-labeled trend indicator (a before/after
    split), not a fitted time-series model, consistent with this codebase's other
    rule-based rolling metrics (e.g. the regime classifier, Markov-switching)."""
    rows = metrics_module.fetch_window(db, user_id, portfolio_id, asset, lookback_days)
    full_metrics = metrics_module.compute_rolling_metrics(db, user_id, portfolio_id, asset, lookback_days)

    alpha_1d = _alpha_for_horizon(
        full_metrics["hit_rate_1d"], full_metrics["directional_accuracy"], full_metrics["sharpe_contribution"]
    )
    alpha_3d = _alpha_for_horizon(
        full_metrics["hit_rate_3d"], full_metrics["directional_accuracy"], full_metrics["sharpe_contribution"]
    )
    alpha_7d = _alpha_for_horizon(
        full_metrics["hit_rate_7d"], full_metrics["directional_accuracy"], full_metrics["sharpe_contribution"]
    )

    alpha_trend = None
    if len(rows) >= 4:
        midpoint = len(rows) // 2
        older_alpha = _alpha_1d_for_subset(rows[:midpoint])
        newer_alpha = _alpha_1d_for_subset(rows[midpoint:])
        if older_alpha is not None and newer_alpha is not None:
            alpha_trend = newer_alpha - older_alpha

    return {
        "asset": asset,
        "alpha_1d": alpha_1d,
        "alpha_3d": alpha_3d,
        "alpha_7d": alpha_7d,
        "alpha_trend": alpha_trend,
        "tier": _tier_for_score(alpha_1d),
        "sample_size": len(rows),
    }


def rank_signals(db: Session, user_id: uuid.UUID, portfolio_id: int, lookback_days: int = 90) -> list[dict]:
    """Every asset with at least one evaluated signal for this (user, portfolio),
    ranked by `alpha_1d` descending — the Signal Leaderboard's data source."""
    assets = list(
        db.scalars(
            select(SignalPerformance.asset)
            .where(SignalPerformance.user_id == user_id, SignalPerformance.portfolio_id == portfolio_id)
            .distinct()
        )
    )

    scores = [compute_alpha_score(db, user_id, portfolio_id, asset, lookback_days) for asset in assets]
    scores.sort(key=lambda entry: entry["alpha_1d"] if entry["alpha_1d"] is not None else -1.0, reverse=True)
    return scores

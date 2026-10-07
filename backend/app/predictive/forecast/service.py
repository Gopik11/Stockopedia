"""Read side of the prediction layer: stored scores and walk-forward metrics,
shaped for the API. Nothing here fits or refits a model, and the same rows
serve every plan — Lite and Enterprise see identical numbers for a symbol."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.forecast import ForecastRun, ForecastScore
from app.predictive.forecast.features import FEATURE_LABELS, FEATURE_SET, HORIZONS, NUMERIC_FEATURES, flat_band
from app.predictive.forecast.models import BASELINES, MODEL_LABELS, PRIMARY
from app.predictive.forecast.pipeline import BENCHMARK, latest_model_version
from app.predictive.forecast.walk_forward import COST_BPS_PER_SIDE, EDGE_MARGIN

DISCLAIMER = "Research score. Not a prediction you should trade. Not investment advice."
NOTES = [
    f"Target: excess return versus {BENCHMARK} over 5, 21 or 63 trading days.",
    "Flat band: |excess| below 1% x sqrt(horizon / 21) counts as flat (0.49% at 5d, 1.00% at 21d, 1.73% at 63d).",
    "Hit rate: share of out-of-sample predictions whose up/flat/down class was right. Sign hit rate: direction "
    "right on non-flat outcomes (coin flip = 50%).",
    f"Long-short and long-only figures are per monthly rebalance, net of {COST_BPS_PER_SIDE:g} bps per trade side "
    "with full turnover.",
    "Universe: today's S&P 500 constituents plus held symbols, so history has survivorship bias.",
    "Prices are split-adjusted daily closes without dividends.",
    "Earnings are not in the model: a score whose horizon contains the next earnings date is shown but not ranked.",
    "News is shown as context only and is not in the score.",
]
FEATURES = [FEATURE_LABELS[name] for name in [*NUMERIC_FEATURES, "sector"]]


def latest_as_of(db: Session) -> date | None:
    return db.scalar(select(func.max(ForecastScore.as_of)))


def model_info(db: Session, model_version: str | None) -> list[dict]:
    if model_version is None:
        return []
    runs = {
        run.horizon: run
        for run in db.scalars(select(ForecastRun).where(ForecastRun.model_version == model_version))
    }
    info = []
    for horizon in HORIZONS:
        run = runs.get(horizon)
        if run is None:
            continue
        metrics = []
        for name in (*BASELINES, *PRIMARY):
            values = (run.metrics or {}).get(name) or {}
            metrics.append({
                "model": name,
                "label": MODEL_LABELS[name],
                "is_baseline": name in BASELINES,
                "shipped": name == run.shipped,
                "mae": values.get("mae"),
                "hit_rate": values.get("hit_rate"),
                "sign_hit_rate": values.get("sign_hit_rate"),
                "long_short_net_mean": values.get("long_short_net_mean"),
                "long_only_net_mean": values.get("long_only_net_mean"),
                "n_test": values.get("n_test", 0),
            })
        shipped_metrics = next((m for m in metrics if m["shipped"]), {})
        info.append({
            "horizon": horizon,
            "shipped": run.shipped,
            "shipped_label": MODEL_LABELS.get(run.shipped, run.shipped),
            "shipped_is_baseline": run.shipped in BASELINES,
            "measured_edge": run.measured_edge,
            "experimental": not run.measured_edge,
            "edge_margin": EDGE_MARGIN,
            "hit_rate": shipped_metrics.get("hit_rate"),
            "sign_hit_rate": shipped_metrics.get("sign_hit_rate"),
            "reason": run.reason,
            "test_start": run.test_start,
            "test_end": run.test_end,
            "months": run.months,
            "trained_through": run.trained_through,
            "universe_size": run.universe_size,
            "flat_band": flat_band(horizon),
            "metrics": metrics,
        })
    return info


def _score(row: ForecastScore) -> dict:
    return {
        "horizon": row.horizon,
        "expected_excess": row.expected_excess,
        "p_up": row.p_up,
        "p_flat": row.p_flat,
        "p_down": row.p_down,
        "interval_low": row.interval_low,
        "interval_high": row.interval_high,
        "in_score": row.in_score,
        "reason": row.reason,
    }


def scores_for(db: Session, symbols: list[str], as_of: date | None = None) -> dict[str, list[dict]]:
    """{symbol: [one score per horizon]} at the latest as-of. Symbols with no
    stored row get null scores (never filled numbers)."""
    as_of = as_of or latest_as_of(db)
    wanted = [s.upper() for s in symbols]
    result: dict[str, list[dict]] = {symbol: [] for symbol in wanted}
    if as_of is not None and wanted:
        rows = db.scalars(
            select(ForecastScore)
            .where(ForecastScore.as_of == as_of, ForecastScore.symbol.in_(wanted))
            .order_by(ForecastScore.symbol, ForecastScore.horizon)
        ).all()
        for row in rows:
            result[row.symbol].append(_score(row))
    for symbol, scores in result.items():
        present = {score["horizon"] for score in scores}
        for horizon in HORIZONS:
            if horizon not in present:
                scores.append({
                    "horizon": horizon, "expected_excess": None, "p_up": None, "p_flat": None, "p_down": None,
                    "interval_low": None, "interval_high": None, "in_score": False,
                    "reason": "Not in the scored universe yet" if as_of else "No scores yet",
                })
        scores.sort(key=lambda score: score["horizon"])
    return result


def universe_ranking(db: Session, horizon: int, limit: int = 100) -> list[dict]:
    """In-score names ranked by expected excess. Empty when the flat baseline
    ships for this horizon: every name then has expected excess 0, and an
    alphabetical list must not pass for a ranking."""
    as_of = latest_as_of(db)
    if as_of is None:
        return []
    version = latest_model_version(db)
    run = db.scalar(
        select(ForecastRun).where(ForecastRun.model_version == version, ForecastRun.horizon == horizon)
    ) if version else None
    if run is None or run.shipped == "flat":
        return []
    rows = db.scalars(
        select(ForecastScore)
        .where(
            ForecastScore.as_of == as_of,
            ForecastScore.horizon == horizon,
            ForecastScore.in_score.is_(True),
            ForecastScore.expected_excess.is_not(None),
        )
        .order_by(ForecastScore.expected_excess.desc(), ForecastScore.symbol)
        .limit(limit)
    ).all()
    return [{"rank": i, "symbol": row.symbol, **_score(row)} for i, row in enumerate(rows, start=1)]


def forecast_block(db: Session, symbol: str | None = None) -> dict:
    version = latest_model_version(db)
    as_of = latest_as_of(db)
    return {
        "symbol": symbol.upper() if symbol else None,
        "as_of": as_of,
        "model_version": version,
        "feature_set": FEATURE_SET,
        "features": FEATURES,
        "benchmark": BENCHMARK,
        "horizons": scores_for(db, [symbol], as_of)[symbol.upper()] if symbol else [],
        "models": model_info(db, version),
        "disclaimer": DISCLAIMER,
        "notes": NOTES,
    }


def weak_share_by_horizon(scores_by_symbol: dict[str, list[dict]], weights: dict[str, float]) -> dict[str, float | None]:
    """Share of portfolio weight in names whose score leans negative (expected
    excess below zero, or down as the most likely class). Context only — no
    trade or weight suggestion is derived from it."""
    result: dict[str, float | None] = {}
    total = sum(abs(w) for w in weights.values()) or 0.0
    for horizon in HORIZONS:
        scored_weight = weak_weight = 0.0
        for symbol, scores in scores_by_symbol.items():
            score = next((s for s in scores if s["horizon"] == horizon), None)
            if score is None or score["expected_excess"] is None:
                continue
            weight = abs(weights.get(symbol, 0.0))
            scored_weight += weight
            probs = {"up": score["p_up"], "flat": score["p_flat"], "down": score["p_down"]}
            if score["expected_excess"] < 0 or max(probs, key=lambda k: probs[k] or 0) == "down":
                weak_weight += weight
        result[f"{horizon}d"] = (weak_weight / total) if total and scored_weight else None
    return result

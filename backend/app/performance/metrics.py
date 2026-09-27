import uuid
from datetime import date as date_type

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.signal import Signal
from app.db.models.signal_metrics import SignalMetrics
from app.db.models.signal_performance import SignalPerformance
from app.market_data import price_history_service
from app.predictive import volatility_forecast
from app.predictive.utils import returns_from_prices

DEFAULT_LOOKBACK_DAYS = 90
EPSILON = 1e-9

Row = tuple[SignalPerformance, Signal]


def fetch_window(db: Session, user_id: uuid.UUID, portfolio_id: int, asset: str, lookback_days: int) -> list[Row]:
    """The evaluated (`SignalPerformance`, originating `Signal`) pairs for one
    (user, portfolio, asset), oldest first — the shared input every metric and the
    alpha engine (`alpha_engine.py`) is computed from."""
    stmt = (
        select(SignalPerformance, Signal)
        .join(Signal, Signal.id == SignalPerformance.signal_id)
        .where(
            SignalPerformance.user_id == user_id,
            SignalPerformance.portfolio_id == portfolio_id,
            SignalPerformance.asset == asset,
        )
        .order_by(SignalPerformance.date)
        .limit(lookback_days)
    )
    return [(row[0], row[1]) for row in db.execute(stmt).all()]


def directional_hit_rate(rows: list[Row], horizon_attr: str, predicted_attr: str) -> float | None:
    """Fraction of rows where the sign of `Signal.<predicted_attr>` (a probability,
    thresholded at 0.5, for `ml_prob_up`; a signed value, thresholded at 0, for
    `trend_direction`) agrees with the sign of `SignalPerformance.<horizon_attr>`."""
    hits = []
    for perf, signal in rows:
        realized = getattr(perf, horizon_attr)
        predicted = getattr(signal, predicted_attr)
        if realized is None or predicted is None:
            continue
        if predicted_attr == "ml_prob_up" and predicted == 0.5:
            continue
        actual_up = realized > 0
        predicted_up = predicted > 0.5 if predicted_attr == "ml_prob_up" else predicted > 0
        hits.append(1.0 if predicted_up == actual_up else 0.0)
    return float(np.mean(hits)) if hits else None


def _alt_volatility_model_errors(
    db: Session, asset: str, signal_date: date_type, realized_vol: float | None
) -> dict[str, float | None]:
    """Best-effort comparison of EWMA/EGARCH forecast error against the same
    realized volatility already used for GARCH (`SignalPerformance.error`, since
    `Signal.volatility_forecast` is GARCH-based — see
    `intelligence.pipeline.DailyIntelligencePipeline._compute_asset_signals`).
    Refits both models on the price history available *before* `signal_date` (what
    would actually have been available at prediction time), rather than persisting a
    3rd/4th forecast on `Signal` itself. A single point-in-time comparison, not a
    rolling series, to avoid refitting on every rolling-metrics call. Returns None
    for a model whenever there isn't enough pre-signal price history to fit it (both
    need at least 20 return observations, like the originals in
    `predictive.volatility_forecast`)."""
    if realized_vol is None:
        return {"ewma": None, "egarch": None}
    try:
        series = price_history_service.get_price_series(db, asset, end=signal_date)
        prices = [point.close_price for point in series.points]
        if len(prices) < 22:
            return {"ewma": None, "egarch": None}
        returns = returns_from_prices(prices).tolist()

        ewma_series = volatility_forecast.ewma_volatility(returns)
        ewma_error = abs(ewma_series[-1] - realized_vol)

        egarch_fit = volatility_forecast.fit_egarch(returns)
        egarch_forecast = volatility_forecast.forecast_egarch(returns, egarch_fit, horizon=1)[0]
        egarch_error = abs(egarch_forecast - realized_vol)

        return {"ewma": float(ewma_error), "egarch": float(egarch_error)}
    except Exception:
        return {"ewma": None, "egarch": None}


def compute_rolling_metrics(
    db: Session, user_id: uuid.UUID, portfolio_id: int, asset: str, lookback_days: int = DEFAULT_LOOKBACK_DAYS
) -> dict:
    """All rolling accuracy/alpha metrics for one (user, portfolio, asset) over its
    last `lookback_days` evaluated signals. Every field is None when there isn't
    enough evaluated data to compute it — never a fabricated number."""
    rows = fetch_window(db, user_id, portfolio_id, asset, lookback_days)

    hit_rate_1d = directional_hit_rate(rows, "horizon_return_1d", "ml_prob_up")
    hit_rate_3d = directional_hit_rate(rows, "horizon_return_3d", "ml_prob_up")
    hit_rate_7d = directional_hit_rate(rows, "horizon_return_7d", "ml_prob_up")
    # `directional_accuracy` tracks a different, simpler signal (the Kalman trend
    # direction) than `hit_rate_*` (the ML classifier) — two genuinely distinct
    # directional calls the pipeline makes per asset, not a duplicate of hit_rate_1d.
    directional_accuracy = directional_hit_rate(rows, "horizon_return_1d", "trend_direction")

    errors = [perf.error for perf, _ in rows if perf.error is not None]
    mae = float(np.mean(errors)) if errors else None
    rmse = float(np.sqrt(np.mean(np.square(errors)))) if errors else None

    vol_relative_errors = [
        perf.error / perf.realized_vol for perf, _ in rows if perf.error is not None and perf.realized_vol
    ]
    volatility_forecast_error = float(np.mean(vol_relative_errors)) if vol_relative_errors else None

    regime_matches = [
        1.0 if perf.realized_regime == signal.regime else 0.0
        for perf, signal in rows
        if perf.realized_regime is not None and signal.regime is not None
    ]
    regime_prediction_accuracy = float(np.mean(regime_matches)) if regime_matches else None

    factor_drift_errors = []
    for perf, signal in rows:
        if perf.horizon_return_1d is None:
            continue
        predicted_drift = 0.0
        if signal.factor_drift:
            predicted_drift = abs(signal.factor_drift.get("market", {}).get("drift_score", 0.0))
        factor_drift_errors.append(abs(predicted_drift - abs(perf.horizon_return_1d)))
    factor_drift_error = float(np.mean(factor_drift_errors)) if factor_drift_errors else None

    correlation_matches = []
    for perf, signal in rows:
        if signal.correlation_spike_prob is None or not perf.realized_vol or perf.horizon_return_1d is None:
            continue
        predicted_spike = signal.correlation_spike_prob > 0.5
        daily_vol_proxy = perf.realized_vol / np.sqrt(252)
        realized_spike = daily_vol_proxy > 0 and abs(perf.horizon_return_1d) > 2 * daily_vol_proxy
        correlation_matches.append(1.0 if predicted_spike == realized_spike else 0.0)
    correlation_spike_accuracy = float(np.mean(correlation_matches)) if correlation_matches else None

    ml_calls = [
        (signal.ml_prob_up > 0.5, perf.horizon_return_1d > 0)
        for perf, signal in rows
        if signal.ml_prob_up is not None and perf.horizon_return_1d is not None
    ]
    true_positives = sum(1 for predicted, actual in ml_calls if predicted and actual)
    false_positives = sum(1 for predicted, actual in ml_calls if predicted and not actual)
    false_negatives = sum(1 for predicted, actual in ml_calls if not predicted and actual)
    true_negatives = sum(1 for predicted, actual in ml_calls if not predicted and not actual)
    ml_precision = (
        true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else None
    )
    ml_recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else None

    alpha_series = [perf.alpha_contribution for perf, _ in rows if perf.alpha_contribution is not None]
    alpha_contribution_rolling = float(np.mean(alpha_series)) if alpha_series else None
    sharpe_contribution = None
    if len(alpha_series) > 1:
        sharpe_contribution = float(np.mean(alpha_series) / (np.std(alpha_series, ddof=1) + EPSILON))
    elif len(alpha_series) == 1:
        sharpe_contribution = float(np.sign(alpha_series[0]))

    alpha_score = None
    if hit_rate_1d is not None and directional_accuracy is not None and sharpe_contribution is not None:
        alpha_score = hit_rate_1d * directional_accuracy * max(sharpe_contribution, 0.0)

    return {
        "hit_rate_1d": hit_rate_1d,
        "hit_rate_3d": hit_rate_3d,
        "hit_rate_7d": hit_rate_7d,
        "mae": mae,
        "rmse": rmse,
        "directional_accuracy": directional_accuracy,
        "volatility_forecast_error": volatility_forecast_error,
        "regime_prediction_accuracy": regime_prediction_accuracy,
        "factor_drift_error": factor_drift_error,
        "correlation_spike_accuracy": correlation_spike_accuracy,
        "ml_precision": ml_precision,
        "ml_recall": ml_recall,
        # Raw counts behind ml_precision/ml_recall — enough to render a real 2x2
        # confusion matrix in the UI rather than a chart implying more precision
        # than two scalar rates actually carry.
        "ml_confusion_matrix": {
            "true_positives": true_positives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
            "true_negatives": true_negatives,
        },
        "alpha_contribution": alpha_contribution_rolling,
        "sharpe_contribution": sharpe_contribution,
        "alpha_score": alpha_score,
        "sample_size": len(rows),
    }


def compute_and_store_metrics(
    db: Session,
    user_id: uuid.UUID,
    org_id: uuid.UUID,
    portfolio_id: int,
    asset: str,
    as_of_date: date_type,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> SignalMetrics:
    rows = fetch_window(db, user_id, portfolio_id, asset, lookback_days)
    metrics_dict = compute_rolling_metrics(db, user_id, portfolio_id, asset, lookback_days)

    if rows:
        latest_perf, latest_signal = rows[-1]
        alt_errors = _alt_volatility_model_errors(db, asset, latest_signal.date, latest_perf.realized_vol)
    else:
        alt_errors = {"ewma": None, "egarch": None}
    metrics_dict["volatility_model_errors"] = {"garch": metrics_dict["mae"], **alt_errors}

    existing = db.scalar(
        select(SignalMetrics).where(
            SignalMetrics.user_id == user_id,
            SignalMetrics.portfolio_id == portfolio_id,
            SignalMetrics.asset == asset,
            SignalMetrics.date == as_of_date,
        )
    )
    if existing is not None:
        existing.metrics_json = metrics_dict
        existing.org_id = org_id
        db.commit()
        db.refresh(existing)
        return existing

    record = SignalMetrics(
        user_id=user_id, org_id=org_id, portfolio_id=portfolio_id, asset=asset, date=as_of_date, metrics_json=metrics_dict
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

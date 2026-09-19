"""Walk-forward backtesting for the ML direction signal
(`predictive.ml_signals.train_and_predict_direction`) against real, ingested
`PriceHistory` — the honest validation step flagged as missing in the
platform's own review: without this, "hit rate"/"alpha score" claims
elsewhere in this app are internally consistent but never checked against
real historical outcomes.

Walk-forward, not a single train/test split: at each step, the model is
retrained using only data strictly *before* the day being predicted, scored
against that day's actual outcome, then the window slides forward one day and
retrains again. A single random train/test split would not rule out
lookahead bias the way this does — a random split can still put a
chronologically later day in the training set. This is deliberately slower
(one model fit per day tested) and is an offline/CLI tool, not something run
on the live request path.
"""

import logging
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.market_data import price_history_service
from app.predictive import ml_signals

logger = logging.getLogger(__name__)

# ml_signals._engineer_features needs > _FEATURE_WINDOW(5)+1 return observations
# to produce even one training row; 40 prices gives it a meaningful sample to
# actually fit a tree ensemble on, not just the bare minimum.
MIN_TRAIN_WINDOW = 40


def backtest_ml_direction_signal(
    db: Session, symbol: str, model_type: str = "gradient_boosting", min_train_window: int = MIN_TRAIN_WINDOW
) -> dict[str, Any]:
    series = price_history_service.get_price_series(db, symbol)
    prices = [point.close_price for point in series.points]
    dates = [point.price_date for point in series.points]

    if len(prices) < min_train_window + 2:
        return _empty_result(
            symbol, f"Need at least {min_train_window + 2} ingested prices for {symbol}; have {len(prices)}."
        )

    predictions: list[dict[str, Any]] = []
    for i in range(min_train_window, len(prices) - 1):
        # Train only on prices[0..i] — day i+1 (the one being predicted) is never
        # part of the slice handed to the model. This is the one line that
        # actually prevents lookahead bias; see `tests/test_walk_forward.py`'s
        # dedicated test for it.
        train_prices = prices[: i + 1]
        try:
            result = ml_signals.train_and_predict_direction(train_prices, model_type)
        except ValidationAppError:
            continue

        actual_return = (prices[i + 1] - prices[i]) / prices[i]
        predicted_up = result["probability_up"] > 0.5
        actual_up = actual_return > 0

        predictions.append(
            {
                "date": dates[i + 1],
                "predicted_probability_up": result["probability_up"],
                "predicted_up": predicted_up,
                "actual_return": actual_return,
                "actual_up": actual_up,
                "correct": predicted_up == actual_up,
            }
        )

    return _summarize(symbol, predictions)


def _summarize(symbol: str, predictions: list[dict[str, Any]]) -> dict[str, Any]:
    if not predictions:
        return _empty_result(symbol, "No predictions could be made (model never converged on any training window).")

    n = len(predictions)
    hit_rate = sum(1 for p in predictions if p["correct"]) / n

    true_positives = sum(1 for p in predictions if p["predicted_up"] and p["actual_up"])
    false_positives = sum(1 for p in predictions if p["predicted_up"] and not p["actual_up"])
    false_negatives = sum(1 for p in predictions if not p["predicted_up"] and p["actual_up"])
    precision = (
        true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else None
    )
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else None

    # Two honest baselines, not just the model's own self-reported number — a
    # "hit rate" is meaningless without something to compare it to.
    always_up_hit_rate = sum(1 for p in predictions if p["actual_up"]) / n
    random_hit_rate = 0.5

    strategy_daily_returns = [
        prediction["actual_return"] if prediction["predicted_up"] else -prediction["actual_return"]
        for prediction in predictions
    ]
    buy_and_hold_daily_returns = [prediction["actual_return"] for prediction in predictions]

    return {
        "symbol": symbol,
        "sample_size": n,
        "date_range": {"start": predictions[0]["date"].isoformat(), "end": predictions[-1]["date"].isoformat()},
        "hit_rate": hit_rate,
        "precision": precision,
        "recall": recall,
        "baseline_always_up_hit_rate": always_up_hit_rate,
        "baseline_random_hit_rate": random_hit_rate,
        "beats_always_up_baseline": hit_rate > always_up_hit_rate,
        "beats_random_baseline": hit_rate > random_hit_rate,
        "mean_daily_strategy_return": float(np.mean(strategy_daily_returns)),
        "mean_daily_buy_and_hold_return": float(np.mean(buy_and_hold_daily_returns)),
        "reason": None,
    }


def _empty_result(symbol: str, reason: str) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "sample_size": 0,
        "date_range": None,
        "hit_rate": None,
        "precision": None,
        "recall": None,
        "baseline_always_up_hit_rate": None,
        "baseline_random_hit_rate": 0.5,
        "beats_always_up_baseline": None,
        "beats_random_baseline": None,
        "mean_daily_strategy_return": None,
        "mean_daily_buy_and_hold_return": None,
        "reason": reason,
    }

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, IsolationForest, RandomForestClassifier

from app.core.exceptions import ValidationAppError

FEATURE_NAMES = [
    "momentum_short",
    "volatility_short",
    "mean_return_short",
    "up_count_short",
    "last_return",
    "momentum_long",
    "volatility_long",
    "distance_from_moving_average",
]
_FEATURE_WINDOW_SHORT = 5
_FEATURE_WINDOW_LONG = 10


def _engineer_features(prices: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Engineers both short- and long-window features rather than only the
    original 5-day-momentum set: `_momentum_long`/`_volatility_long` (10-day)
    capture a medium-term trend and vol regime the 5-day window can't see, and
    `distance_from_moving_average` is a genuinely different *kind* of signal
    (mean-reversion-flavored — how far price has stretched from its own recent
    average) rather than another momentum variant. Added after a real
    walk-forward backtest (`app.backtesting.walk_forward`) against 2 years of
    real market data showed the original 5-feature model failing to beat a
    coin flip on most of the ticker universe — see the backend README's
    backtesting design notes for the honest before/after comparison."""
    returns = prices[1:] / prices[:-1] - 1.0
    n = len(returns)
    if n <= _FEATURE_WINDOW_LONG + 1:
        raise ValidationAppError(
            f"Need more than {_FEATURE_WINDOW_LONG + 1} return observations to engineer ML features"
        )

    rows = []
    targets = []
    for i in range(_FEATURE_WINDOW_LONG, n):
        recent_short = returns[i - _FEATURE_WINDOW_SHORT : i]
        recent_long = returns[i - _FEATURE_WINDOW_LONG : i]

        momentum_short = float(np.sum(recent_short))
        volatility_short = float(np.std(recent_short, ddof=1))
        mean_return_short = float(np.mean(recent_short))
        up_count_short = float(np.sum(recent_short > 0))
        last_return = float(recent_short[-1])

        momentum_long = float(np.sum(recent_long))
        volatility_long = float(np.std(recent_long, ddof=1))

        # `returns[i-1]` ends at `prices[i]` (returns[j] = prices[j+1]/prices[j] - 1),
        # so `prices[i]` is the "current" price as of this feature row — the
        # moving average must end there too, not include the not-yet-seen future.
        recent_prices_long = prices[i - _FEATURE_WINDOW_LONG + 1 : i + 1]
        moving_average_long = float(np.mean(recent_prices_long))
        current_price = float(prices[i])
        distance_from_moving_average = (
            (current_price / moving_average_long - 1.0) if moving_average_long > 0 else 0.0
        )

        rows.append(
            [
                momentum_short,
                volatility_short,
                mean_return_short,
                up_count_short,
                last_return,
                momentum_long,
                volatility_long,
                distance_from_moving_average,
            ]
        )
        targets.append(1 if returns[i] > 0 else 0)

    return np.array(rows), np.array(targets)


def train_and_predict_direction(prices: list[float], model_type: str = "gradient_boosting") -> dict:
    """Trains a fresh classifier on the engineered features from the supplied price history and
    predicts the direction of the next period. Trained per-request (no persisted model) — see the
    backend README for how to move this to a scheduled training pipeline instead."""
    prices_arr = np.asarray(prices, dtype=float)
    features, targets = _engineer_features(prices_arr)

    if len(np.unique(targets)) < 2:
        raise ValidationAppError("Need both up and down periods in history to train a directional model")

    train_features, latest_features = features[:-1], features[-1:]
    train_targets = targets[:-1]

    if model_type == "random_forest":
        model = RandomForestClassifier(n_estimators=200, max_depth=4, random_state=42)
    else:
        model = GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=42)

    model.fit(train_features, train_targets)
    probability_up = float(model.predict_proba(latest_features)[0][1])
    train_accuracy = float(model.score(train_features, train_targets))

    return {
        "model_type": model_type,
        "probability_up": probability_up,
        "probability_down": 1.0 - probability_up,
        "train_accuracy": train_accuracy,
        "feature_importances": dict(zip(FEATURE_NAMES, model.feature_importances_.tolist())),
    }


def detect_anomalies(prices: list[float], contamination: float = 0.05) -> dict:
    prices_arr = np.asarray(prices, dtype=float)
    returns = prices_arr[1:] / prices_arr[:-1] - 1.0
    if len(returns) < 20:
        raise ValidationAppError("Need at least 20 returns for anomaly detection")

    features = returns.reshape(-1, 1)
    model = IsolationForest(contamination=contamination, random_state=42)
    labels = model.fit_predict(features)  # -1 = anomaly, 1 = normal
    scores = model.decision_function(features)

    anomaly_indices = [i for i, label in enumerate(labels) if label == -1]

    return {
        "anomaly_indices": anomaly_indices,
        "anomaly_scores": scores.tolist(),
        "is_latest_anomaly": bool(labels[-1] == -1),
        "num_anomalies": len(anomaly_indices),
    }

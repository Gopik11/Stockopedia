import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.predictive import ml_signals


def _synthetic_prices(n: int = 60, seed: int = 1) -> list[float]:
    rng = np.random.default_rng(seed)
    return (100 * np.cumprod(1 + rng.normal(0.0002, 0.01, n))).tolist()


def test_train_and_predict_direction_gradient_boosting():
    prices = _synthetic_prices(80, seed=2)
    result = ml_signals.train_and_predict_direction(prices, "gradient_boosting")

    assert 0.0 <= result["probability_up"] <= 1.0
    assert result["probability_down"] == pytest.approx(1.0 - result["probability_up"])
    assert 0.0 <= result["train_accuracy"] <= 1.0
    assert set(result["feature_importances"].keys()) == set(ml_signals.FEATURE_NAMES)


def test_train_and_predict_direction_random_forest():
    prices = _synthetic_prices(80, seed=3)
    result = ml_signals.train_and_predict_direction(prices, "random_forest")
    assert result["model_type"] == "random_forest"
    assert 0.0 <= result["probability_up"] <= 1.0


def test_train_and_predict_direction_requires_enough_data():
    with pytest.raises(ValidationAppError):
        ml_signals.train_and_predict_direction([100, 101, 102, 103, 104, 105, 106])


def test_detect_anomalies_flags_injected_outlier():
    rng = np.random.default_rng(4)
    prices = [100.0]
    for _ in range(50):
        prices.append(prices[-1] * (1 + rng.normal(0, 0.005)))
    prices.append(prices[-1] * 1.5)  # inject an obvious 50% jump

    result = ml_signals.detect_anomalies(prices, contamination=0.05)

    assert result["is_latest_anomaly"] is True
    assert result["num_anomalies"] >= 1


def test_detect_anomalies_requires_minimum_returns():
    with pytest.raises(ValidationAppError):
        ml_signals.detect_anomalies([100, 101, 102])

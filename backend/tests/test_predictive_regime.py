import numpy as np
import pytest

from app.predictive import regime_detection as rd


def test_kalman_trend_smooths_noisy_prices():
    rng = np.random.default_rng(5)
    true_level = np.linspace(100, 110, 100)
    noisy_prices = (true_level + rng.normal(0, 2.0, 100)).tolist()

    result = rd.kalman_trend(noisy_prices)

    assert np.std(result["level"]) < np.std(noisy_prices)
    assert result["direction"] in {"up", "down", "flat"}


def test_classify_regime_returns_valid_label():
    rng = np.random.default_rng(2)
    prices = (100 * np.cumprod(1 + rng.normal(0.0005, 0.01, 60))).tolist()

    result = rd.classify_regime(prices, window=20)

    assert result["label"] in rd.VALID_LABELS


def test_classify_regime_detects_liquidity_crisis_style_crash():
    # A calm period (tiny alternating moves -> low volatility) followed by a crash period with large,
    # net-negative daily swings -> high volatility *and* a steep drawdown. A perfectly smooth geometric
    # decline would have near-zero realized volatility and wrongly look calm to a vol-based classifier.
    calm = [100.0]
    for i in range(20):
        calm.append(calm[-1] * (1.001 if i % 2 == 0 else 0.999))

    crash_moves = [-0.08, 0.03, -0.09, 0.02, -0.10, 0.03, -0.08, 0.02, -0.09, 0.03, -0.08, 0.02, -0.07, 0.03]
    crash = [calm[-1]]
    for move in crash_moves:
        crash.append(crash[-1] * (1 + move))

    prices = calm + crash[1:]

    result = rd.classify_regime(prices, window=15)

    assert result["drawdown"] < -0.15
    assert result["volatility_ratio"] > 1.3
    assert result["label"] in {"liquidity-crisis", "rate-shock", "risk-off"}


def test_two_state_markov_switching_transition_rows_sum_to_one():
    rng = np.random.default_rng(9)
    prices = (100 * np.cumprod(1 + rng.normal(0, 0.01, 80))).tolist()

    result = rd.two_state_markov_switching(prices, window=10)

    for row in result["transition_matrix"]:
        total = sum(row)
        assert total == pytest.approx(1.0, abs=1e-6) or total == pytest.approx(0.0, abs=1e-6)
    assert result["current_state"] in {"low-vol", "high-vol"}


def test_regime_history_returns_multiple_points():
    rng = np.random.default_rng(4)
    prices = (100 * np.cumprod(1 + rng.normal(0, 0.01, 80))).tolist()

    history = rd.regime_history(prices, window=20, step=5)

    assert len(history) > 1
    assert all(h["label"] in rd.VALID_LABELS for h in history)

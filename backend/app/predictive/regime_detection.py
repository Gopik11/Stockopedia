import numpy as np

from app.core.exceptions import ValidationAppError

VALID_LABELS = ["momentum", "mean-reversion", "risk-on", "risk-off", "rate-shock", "liquidity-crisis"]


def kalman_trend(prices: list[float], process_variance: float = 1e-5, measurement_variance: float = 1e-2) -> dict:
    """1D local-level Kalman filter: treats the price series as a noisy observation of a slowly-moving
    underlying level, and extracts that level (and its period-over-period change, i.e. trend)."""
    prices_arr = np.asarray(prices, dtype=float)
    n = len(prices_arr)
    if n < 2:
        raise ValidationAppError("At least two prices are required for Kalman filtering")

    level = np.zeros(n)
    variance = np.zeros(n)
    level[0] = prices_arr[0]
    variance[0] = 1.0

    for t in range(1, n):
        predicted_level = level[t - 1]
        predicted_variance = variance[t - 1] + process_variance

        kalman_gain = predicted_variance / (predicted_variance + measurement_variance)
        level[t] = predicted_level + kalman_gain * (prices_arr[t] - predicted_level)
        variance[t] = (1 - kalman_gain) * predicted_variance

    trend = np.diff(level, prepend=level[0])
    recent_trend = trend[-5:] if len(trend) >= 5 else trend
    direction = "up" if recent_trend.mean() > 0 else "down" if recent_trend.mean() < 0 else "flat"

    return {
        "level": level.tolist(),
        "trend": trend.tolist(),
        "direction": direction,
        "current_level": float(level[-1]),
        "current_trend": float(trend[-1]),
    }


def classify_regime(prices: list[float], window: int = 20) -> dict:
    """Heuristic, rule-based regime classifier over volatility, trend, drawdown, and return
    autocorrelation. This is a deterministic classifier, not a fitted statistical regime-switching
    model — see `two_state_markov_switching` for the (simplified) latter."""
    prices_arr = np.asarray(prices, dtype=float)
    if len(prices_arr) < window + 5:
        raise ValidationAppError(f"Need at least {window + 5} prices to classify a regime")

    returns = prices_arr[1:] / prices_arr[:-1] - 1.0
    recent_returns = returns[-window:]
    recent_prices = prices_arr[-(window + 1) :]

    volatility = float(np.std(recent_returns, ddof=1) * np.sqrt(252))
    historical_volatility = float(np.std(returns, ddof=1) * np.sqrt(252))
    vol_ratio = volatility / historical_volatility if historical_volatility > 0 else 1.0

    trend = kalman_trend(recent_prices.tolist())["current_trend"]
    cumulative_return = float(recent_prices[-1] / recent_prices[0] - 1.0)

    running_max = np.maximum.accumulate(recent_prices)
    drawdown = float(np.min((recent_prices - running_max) / running_max))

    autocorr = float(np.corrcoef(recent_returns[:-1], recent_returns[1:])[0, 1]) if len(recent_returns) > 2 else 0.0
    if np.isnan(autocorr):
        autocorr = 0.0

    if drawdown < -0.20 and vol_ratio > 2.5:
        label = "liquidity-crisis"
    elif vol_ratio > 2.0 and drawdown < -0.08:
        label = "rate-shock"
    elif vol_ratio > 1.3 and cumulative_return < 0:
        label = "risk-off"
    elif vol_ratio < 0.8 and cumulative_return > 0:
        label = "risk-on"
    elif autocorr > 0.1 and abs(cumulative_return) > 0.02:
        label = "momentum"
    else:
        label = "mean-reversion"

    return {
        "label": label,
        "volatility": volatility,
        "volatility_ratio": vol_ratio,
        "trend": trend,
        "cumulative_return": cumulative_return,
        "drawdown": drawdown,
        "autocorrelation": autocorr,
    }


def regime_history(prices: list[float], window: int = 20, step: int = 5) -> list[dict]:
    history = []
    for end in range(window + 5, len(prices) + 1, step):
        segment = prices[:end]
        result = classify_regime(segment, window=window)
        history.append({"index": end - 1, **result})
    return history


def two_state_markov_switching(prices: list[float], window: int = 10) -> dict:
    """Simplified two-state (low-vol / high-vol) Markov-switching model: states are assigned by a
    rolling-volatility threshold (rather than jointly estimated via EM/MLE, as a full Markov-switching
    AR model would), then the transition matrix between those states is estimated empirically from the
    observed sequence. This is a deliberate simplification, documented as such."""
    prices_arr = np.asarray(prices, dtype=float)
    if len(prices_arr) < window + 10:
        raise ValidationAppError(f"Need at least {window + 10} prices for regime switching analysis")

    returns = prices_arr[1:] / prices_arr[:-1] - 1.0
    rolling_vol = np.array(
        [np.std(returns[max(0, i - window) : i + 1], ddof=1) if i >= 1 else 0.0 for i in range(len(returns))]
    )
    positive_vols = rolling_vol[rolling_vol > 0]
    threshold = float(np.median(positive_vols)) if len(positive_vols) > 0 else 0.0
    states = (rolling_vol > threshold).astype(int)  # 0 = low-vol, 1 = high-vol

    transitions = np.zeros((2, 2))
    for i in range(1, len(states)):
        transitions[states[i - 1], states[i]] += 1
    row_sums = transitions.sum(axis=1, keepdims=True)
    transition_matrix = np.divide(transitions, row_sums, out=np.zeros_like(transitions), where=row_sums != 0)

    current_state = "high-vol" if states[-1] == 1 else "low-vol"
    persistence = {
        "low-vol": float(transition_matrix[0, 0]),
        "high-vol": float(transition_matrix[1, 1]),
    }

    return {
        "current_state": current_state,
        "state_series": ["high-vol" if s == 1 else "low-vol" for s in states.tolist()],
        "transition_matrix": transition_matrix.tolist(),
        "persistence": persistence,
    }

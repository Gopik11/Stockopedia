import numpy as np

from app.core.exceptions import ValidationAppError


def rolling_correlation(returns_a: list[float], returns_b: list[float], window: int = 20) -> list[float]:
    if len(returns_a) != len(returns_b):
        raise ValidationAppError("Return series must have the same length")

    a = np.asarray(returns_a, dtype=float)
    b = np.asarray(returns_b, dtype=float)
    n = len(a)
    if n < window + 1:
        raise ValidationAppError(f"Need at least {window + 1} observations for rolling correlation")

    correlations = []
    for end in range(window, n + 1):
        window_a = a[end - window : end]
        window_b = b[end - window : end]
        if np.std(window_a) > 0 and np.std(window_b) > 0:
            correlations.append(float(np.corrcoef(window_a, window_b)[0, 1]))
        else:
            correlations.append(0.0)
    return correlations


def predict_correlation_spike(correlations: list[float], horizon: int = 5, spike_threshold: float = 0.8) -> dict:
    if len(correlations) < 3:
        raise ValidationAppError("Need at least 3 rolling correlation estimates to forecast a spike")

    x = np.arange(len(correlations))
    slope, intercept = np.polyfit(x, correlations, 1)
    forecast_x = np.arange(len(correlations), len(correlations) + horizon)
    forecast = np.clip(slope * forecast_x + intercept, -1.0, 1.0).tolist()

    will_spike = any(abs(v) >= spike_threshold for v in forecast)
    periods_to_spike = next((i + 1 for i, v in enumerate(forecast) if abs(v) >= spike_threshold), None)

    return {
        "current_correlation": float(correlations[-1]),
        "slope_per_period": float(slope),
        "forecast": forecast,
        "will_spike": will_spike,
        "periods_to_spike": periods_to_spike,
    }


def stress_propagation(
    shock_symbol: str,
    shock_pct: float,
    returns_by_symbol: dict[str, list[float]],
    weights: dict[str, float],
) -> dict:
    """Propagates a hypothetical shock to `shock_symbol` through the rest of the portfolio using each
    other position's historical co-movement sensitivity to it: sensitivity_i = cov(r_i, r_shock) /
    var(r_shock), so position i's implied shock is sensitivity_i * shock_pct."""
    if shock_symbol not in returns_by_symbol:
        raise ValidationAppError(f"{shock_symbol} not present in returns_by_symbol")

    lengths = {len(v) for v in returns_by_symbol.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All return series must have the same length")

    shock_returns = np.asarray(returns_by_symbol[shock_symbol], dtype=float)
    shock_variance = float(np.var(shock_returns, ddof=1))

    impacts: dict[str, float] = {}
    for symbol, returns in returns_by_symbol.items():
        returns_arr = np.asarray(returns, dtype=float)
        if symbol == shock_symbol:
            sensitivity = 1.0
        elif shock_variance > 0:
            sensitivity = float(np.cov(returns_arr, shock_returns)[0, 1] / shock_variance)
        else:
            sensitivity = 0.0
        impacts[symbol] = sensitivity * shock_pct

    total_weight = sum(weights.get(s, 0.0) for s in returns_by_symbol)
    portfolio_impact = 0.0
    if total_weight > 0:
        for symbol, impact in impacts.items():
            portfolio_impact += (weights.get(symbol, 0.0) / total_weight) * impact

    return {
        "shock_symbol": shock_symbol,
        "shock_pct": shock_pct,
        "position_impacts": impacts,
        "portfolio_impact_pct": portfolio_impact,
    }

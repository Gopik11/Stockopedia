import numpy as np
import pandas as pd

from app.core.exceptions import ValidationAppError


def calculate_returns(prices: list[float]) -> np.ndarray:
    array = np.asarray(prices, dtype=float)
    if len(array) < 2:
        raise ValidationAppError("At least two prices are required to compute returns")
    return array[1:] / array[:-1] - 1.0


def calculate_volatility(prices: list[float], annualize: bool = True, periods_per_year: int = 252) -> float:
    returns = calculate_returns(prices)
    volatility = float(np.std(returns, ddof=1))
    if annualize:
        volatility *= float(np.sqrt(periods_per_year))
    return volatility


def calculate_max_drawdown(prices: list[float]) -> dict:
    array = np.asarray(prices, dtype=float)
    if len(array) < 2:
        raise ValidationAppError("At least two prices are required to compute drawdown")

    running_max = np.maximum.accumulate(array)
    drawdown_series = (array - running_max) / running_max

    trough_index = int(np.argmin(drawdown_series))
    peak_index = int(np.argmax(array[: trough_index + 1])) if trough_index > 0 else 0
    max_drawdown = float(drawdown_series[trough_index])

    return {
        "max_drawdown": max_drawdown,
        "drawdown_series": drawdown_series.tolist(),
        "peak_index": peak_index,
        "trough_index": trough_index,
    }


def calculate_correlation_matrix(returns_by_symbol: dict[str, list[float]]) -> dict:
    if len(returns_by_symbol) < 2:
        raise ValidationAppError("At least two return series are required to compute correlations")

    lengths = {len(series) for series in returns_by_symbol.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All return series must have the same length")

    frame = pd.DataFrame(returns_by_symbol)
    correlation = frame.corr()

    symbols = list(correlation.columns)
    matrix = correlation.to_numpy().tolist()
    return {"symbols": symbols, "matrix": matrix}

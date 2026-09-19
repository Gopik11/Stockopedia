import numpy as np
import pandas as pd
from scipy.optimize import minimize

from app.core.exceptions import ValidationAppError


def build_covariance_matrix(returns_by_symbol: dict[str, list[float]]) -> tuple[list[str], np.ndarray]:
    lengths = {len(series) for series in returns_by_symbol.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All return series must have the same length")
    if lengths.pop() < 2:
        raise ValidationAppError("At least two return observations are required")

    frame = pd.DataFrame(returns_by_symbol)
    symbols = list(frame.columns)
    covariance = frame.cov().to_numpy()
    return symbols, covariance


def _bounds_and_constraints(
    symbols: list[str],
    max_weight: float | None,
    sector_caps: dict[str, float] | None,
    region_caps: dict[str, float] | None,
    sectors: dict[str, str] | None,
    regions: dict[str, str] | None,
) -> tuple[list[tuple[float, float]], list[dict]]:
    bounds = [(0.0, max_weight if max_weight is not None else 1.0) for _ in symbols]
    constraints: list[dict] = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]

    def add_group_caps(caps: dict[str, float] | None, group_of: dict[str, str] | None) -> None:
        if not caps:
            return
        for group, cap in caps.items():
            indices = [i for i, symbol in enumerate(symbols) if (group_of or {}).get(symbol) == group]
            if not indices:
                continue
            constraints.append({"type": "ineq", "fun": (lambda w, idx=indices, c=cap: c - np.sum(w[idx]))})

    add_group_caps(sector_caps, sectors)
    add_group_caps(region_caps, regions)
    return bounds, constraints


def _summarize(weights: dict[str, float], returns_by_symbol: dict[str, list[float]], symbols: list[str], covariance: np.ndarray) -> dict:
    w = np.array([weights[symbol] for symbol in symbols])
    mean_returns = np.array([float(np.mean(returns_by_symbol[symbol])) for symbol in symbols])
    expected_return = float(w @ mean_returns)
    expected_volatility = float(np.sqrt(max(w @ covariance @ w, 0.0)))
    sharpe_ratio = expected_return / expected_volatility if expected_volatility > 0 else 0.0
    return {
        "weights": weights,
        "expected_return": expected_return,
        "expected_volatility": expected_volatility,
        "sharpe_ratio": sharpe_ratio,
    }


def _run(objective, symbols: list[str], returns_by_symbol: dict[str, list[float]], covariance: np.ndarray, bounds, constraints) -> dict:
    n = len(symbols)
    result = minimize(
        objective, x0=np.repeat(1.0 / n, n), method="SLSQP", bounds=bounds, constraints=constraints
    )
    if not result.success:
        raise ValidationAppError(f"Optimization failed to converge: {result.message}")

    weights = dict(zip(symbols, result.x.tolist()))
    return _summarize(weights, returns_by_symbol, symbols, covariance)


def minimize_variance(
    returns_by_symbol: dict[str, list[float]],
    max_weight: float | None = None,
    sector_caps: dict[str, float] | None = None,
    region_caps: dict[str, float] | None = None,
    sectors: dict[str, str] | None = None,
    regions: dict[str, str] | None = None,
) -> dict:
    symbols, covariance = build_covariance_matrix(returns_by_symbol)
    bounds, constraints = _bounds_and_constraints(symbols, max_weight, sector_caps, region_caps, sectors, regions)

    def objective(w: np.ndarray) -> float:
        return float(w @ covariance @ w)

    return _run(objective, symbols, returns_by_symbol, covariance, bounds, constraints)


def maximize_sharpe(
    returns_by_symbol: dict[str, list[float]],
    risk_free_rate: float = 0.0,
    max_weight: float | None = None,
    sector_caps: dict[str, float] | None = None,
    region_caps: dict[str, float] | None = None,
    sectors: dict[str, str] | None = None,
    regions: dict[str, str] | None = None,
) -> dict:
    symbols, covariance = build_covariance_matrix(returns_by_symbol)
    mean_returns = np.array([float(np.mean(returns_by_symbol[symbol])) for symbol in symbols])
    bounds, constraints = _bounds_and_constraints(symbols, max_weight, sector_caps, region_caps, sectors, regions)

    def objective(w: np.ndarray) -> float:
        portfolio_return = float(w @ mean_returns)
        portfolio_vol = float(np.sqrt(max(w @ covariance @ w, 0.0)))
        if portfolio_vol == 0:
            return 0.0
        return -(portfolio_return - risk_free_rate) / portfolio_vol

    return _run(objective, symbols, returns_by_symbol, covariance, bounds, constraints)


def risk_parity(
    returns_by_symbol: dict[str, list[float]],
    max_weight: float | None = None,
    sector_caps: dict[str, float] | None = None,
    region_caps: dict[str, float] | None = None,
    sectors: dict[str, str] | None = None,
    regions: dict[str, str] | None = None,
) -> dict:
    symbols, covariance = build_covariance_matrix(returns_by_symbol)
    bounds, constraints = _bounds_and_constraints(symbols, max_weight, sector_caps, region_caps, sectors, regions)

    def objective(w: np.ndarray) -> float:
        portfolio_variance = float(w @ covariance @ w)
        if portfolio_variance <= 0:
            return 0.0
        marginal_contribution = covariance @ w
        risk_contributions = w * marginal_contribution / portfolio_variance
        target = np.mean(risk_contributions)
        return float(np.sum((risk_contributions - target) ** 2))

    return _run(objective, symbols, returns_by_symbol, covariance, bounds, constraints)

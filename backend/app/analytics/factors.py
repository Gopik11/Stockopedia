import numpy as np
import pandas as pd

from app.core.exceptions import ValidationAppError

DEFAULT_FACTOR_NAMES = ["market", "size", "value", "momentum", "quality"]


def generate_synthetic_factor_returns(
    num_periods: int, factor_names: list[str] | None = None, seed: int = 42
) -> pd.DataFrame:
    """Deterministic stand-in for a real factor data vendor (e.g. Barra, Axioma).

    Swap this for a real loader without touching the regression or exposure
    functions below — they only depend on the returned DataFrame's shape.
    """
    names = factor_names or DEFAULT_FACTOR_NAMES
    if num_periods < 2:
        raise ValidationAppError("At least two periods are required to generate factor returns")

    rng = np.random.default_rng(seed)
    data = {name: rng.normal(loc=0.0002, scale=0.01, size=num_periods) for name in names}
    return pd.DataFrame(data)


def compute_instrument_betas(
    instrument_returns: list[float],
    factor_returns: pd.DataFrame,
    method: str = "ols",
    ridge_alpha: float = 1.0,
) -> dict[str, float]:
    y = np.asarray(instrument_returns, dtype=float)
    x = factor_returns.to_numpy()

    if len(y) != x.shape[0]:
        raise ValidationAppError("instrument_returns length must match the factor return period count")
    if len(y) <= x.shape[1]:
        raise ValidationAppError("Need more return observations than factors to run a regression")

    design = np.column_stack([np.ones(len(y)), x])

    if method == "ridge":
        n_features = design.shape[1]
        penalty = ridge_alpha * np.eye(n_features)
        penalty[0, 0] = 0.0
        coefficients = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    else:
        coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)

    betas = {"alpha": float(coefficients[0])}
    for name, coefficient in zip(factor_returns.columns, coefficients[1:]):
        betas[name] = float(coefficient)
    return betas


def compute_portfolio_exposures(
    instrument_betas: dict[str, dict[str, float]], weights: dict[str, float]
) -> dict[str, float]:
    total_weight = sum(weights.get(symbol, 0.0) for symbol in instrument_betas)
    if total_weight == 0:
        raise ValidationAppError("Total portfolio weight must be greater than zero")

    factor_names: set[str] = set()
    for betas in instrument_betas.values():
        factor_names.update(name for name in betas if name != "alpha")

    exposures = {factor: 0.0 for factor in factor_names}
    for symbol, betas in instrument_betas.items():
        normalized_weight = weights.get(symbol, 0.0) / total_weight
        for factor in factor_names:
            exposures[factor] += normalized_weight * betas.get(factor, 0.0)
    return exposures


def compute_factor_correlation(factor_returns: pd.DataFrame) -> dict:
    correlation = factor_returns.corr()
    return {"symbols": list(correlation.columns), "matrix": correlation.to_numpy().tolist()}

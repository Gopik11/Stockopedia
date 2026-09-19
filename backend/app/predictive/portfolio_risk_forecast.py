import numpy as np
import pandas as pd

from app.core.exceptions import ValidationAppError
from app.predictive.factor_forecast import forecast_beta_drift, rolling_betas
from app.predictive.volatility_forecast import ewma_volatility


def forward_covariance_matrix(returns_by_symbol: dict[str, list[float]], ewma_lambda: float = 0.94) -> dict:
    """Forward covariance = D_forward * R_historical * D_forward, where D_forward holds each asset's
    EWMA-forecasted (forward-looking) volatility and R_historical is the historical correlation
    matrix. Correlation itself is assumed to persist over the forecast horizon — a standard, but
    explicit, simplification (see `predict.stress` for correlation *trend* forecasting instead)."""
    lengths = {len(v) for v in returns_by_symbol.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All return series must have the same length")

    symbols = list(returns_by_symbol.keys())
    frame = pd.DataFrame(returns_by_symbol)
    correlation = frame.corr().to_numpy()

    forward_vols_annual = []
    for symbol in symbols:
        ewma_series = ewma_volatility(returns_by_symbol[symbol], ewma_lambda)
        forward_vols_annual.append(ewma_series[-1])

    forward_vols_annual_arr = np.array(forward_vols_annual)
    forward_vols_period = forward_vols_annual_arr / np.sqrt(252)
    forward_covariance = np.outer(forward_vols_period, forward_vols_period) * correlation

    return {
        "symbols": symbols,
        "forward_volatility": dict(zip(symbols, forward_vols_annual_arr.tolist())),
        "expected_correlation": correlation.tolist(),
        "forward_covariance": forward_covariance.tolist(),
    }


def forward_portfolio_volatility(
    forward_covariance: list[list[float]], symbols: list[str], weights: dict[str, float]
) -> float:
    total_weight = sum(weights.get(s, 0.0) for s in symbols)
    if total_weight == 0:
        raise ValidationAppError("Total portfolio weight must be greater than zero")

    w = np.array([weights.get(s, 0.0) / total_weight for s in symbols])
    cov = np.array(forward_covariance)
    variance = float(w @ cov @ w)
    return float(np.sqrt(max(variance, 0.0)) * np.sqrt(252))


def monte_carlo_expected_drawdown(
    forward_covariance: list[list[float]],
    symbols: list[str],
    weights: dict[str, float],
    horizon_days: int = 20,
    num_simulations: int = 2000,
    seed: int = 42,
) -> dict:
    total_weight = sum(weights.get(s, 0.0) for s in symbols)
    if total_weight == 0:
        raise ValidationAppError("Total portfolio weight must be greater than zero")

    w = np.array([weights.get(s, 0.0) / total_weight for s in symbols])
    cov = np.array(forward_covariance)

    rng = np.random.default_rng(seed)
    jitter = np.eye(len(symbols)) * 1e-12
    try:
        cholesky = np.linalg.cholesky(cov + jitter)
    except np.linalg.LinAlgError:
        cholesky = np.linalg.cholesky(cov + np.eye(len(symbols)) * 1e-6)

    max_drawdowns = []
    for _ in range(num_simulations):
        shocks = rng.standard_normal((horizon_days, len(symbols))) @ cholesky.T
        asset_paths = np.cumprod(1 + shocks, axis=0)
        portfolio_path = asset_paths @ w
        portfolio_path = np.concatenate([[1.0], portfolio_path])
        running_max = np.maximum.accumulate(portfolio_path)
        drawdown = (portfolio_path - running_max) / running_max
        max_drawdowns.append(float(np.min(drawdown)))

    max_drawdowns_arr = np.array(max_drawdowns)
    return {
        "expected_drawdown": float(np.mean(max_drawdowns_arr)),
        "worst_case_drawdown_95pct": float(np.percentile(max_drawdowns_arr, 5)),
        "horizon_days": horizon_days,
        "num_simulations": num_simulations,
    }


def forward_factor_exposures(
    instrument_returns: dict[str, list[float]], factor_returns: dict[str, list[float]], rolling_window: int = 20
) -> dict[str, dict[str, float]]:
    exposures: dict[str, dict[str, float]] = {}
    for symbol, inst_returns in instrument_returns.items():
        exposures[symbol] = {}
        for factor_name, fac_returns in factor_returns.items():
            betas = rolling_betas(inst_returns, fac_returns, rolling_window)
            drift = forecast_beta_drift(betas, horizon=1)
            exposures[symbol][factor_name] = drift["forecast"][0]
    return exposures

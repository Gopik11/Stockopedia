"""Computes allocation weights for a fresh (no current-holdings) model portfolio
across a candidate symbol list, using each symbol's real ingested price history.

Deliberately not `optimization.optimizer.OptimizerCore` — that class always starts
from an account's *existing* positions (current weights, turnover limits,
rebalance plans). A model portfolio being built from scratch for a stated risk
profile has none of that, so this module reuses the same real, historical
building blocks (`forward_covariance_matrix`, real historical mean returns) but
solves independently, with a simpler objective chosen directly from the user's
stated risk tolerance rather than a `method` parameter."""

from datetime import datetime, timedelta, timezone

import numpy as np
from scipy.optimize import minimize

from app.core.exceptions import ValidationAppError
from app.market_data import price_history_service
from app.predictive.portfolio_risk_forecast import forward_covariance_matrix
from app.predictive.utils import returns_from_prices

# Heuristic, named per risk tier — not fitted values, same spirit as this codebase's
# other documented heuristics (e.g. `optimization.optimizer.HISTORICAL_TILT_SCALE`).
RISK_PROFILES: dict[str, dict] = {
    "low": {"objective": "min_variance", "max_weight": 0.20},
    "moderate": {"objective": "risk_parity", "max_weight": 0.30},
    "high": {"objective": "max_sharpe", "max_weight": 0.40},
}


def _historical_annualized_return(returns: list[float]) -> float:
    return float(np.mean(returns)) * 252


def compute_allocation(db, symbols: list[str], risk_tolerance: str, lookback_days: int = 252) -> dict:
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=lookback_days)

    returns_by_symbol: dict[str, list[float]] = {}
    for symbol in symbols:
        series = price_history_service.get_price_series(db, symbol, start=start, end=end)
        prices = [point.close_price for point in series.points]
        if len(prices) < 2:
            continue
        returns_by_symbol[symbol] = returns_from_prices(prices).tolist()

    usable = list(returns_by_symbol.keys())
    if len(usable) < 2:
        raise ValidationAppError("Need at least two eligible symbols with real price history to build a portfolio")

    min_length = min(len(series) for series in returns_by_symbol.values())
    returns_by_symbol = {symbol: series[-min_length:] for symbol, series in returns_by_symbol.items()}

    profile = RISK_PROFILES[risk_tolerance]
    forward = forward_covariance_matrix(returns_by_symbol)
    covariance = np.array(forward["forward_covariance"])
    expected_returns = np.array([_historical_annualized_return(returns_by_symbol[symbol]) for symbol in usable])

    n = len(usable)
    max_weight = profile["max_weight"]
    bounds = [(0.0, max_weight) for _ in usable]
    constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    x0 = np.repeat(1.0 / n, n)

    def min_variance_objective(w: np.ndarray) -> float:
        return float(w @ covariance @ w)

    def risk_parity_objective(w: np.ndarray) -> float:
        portfolio_variance = float(w @ covariance @ w)
        if portfolio_variance <= 0:
            return 0.0
        marginal_contribution = covariance @ w
        risk_contributions = w * marginal_contribution / portfolio_variance
        target = np.mean(risk_contributions)
        return float(np.sum((risk_contributions - target) ** 2))

    def max_sharpe_objective(w: np.ndarray) -> float:
        portfolio_return = float(w @ expected_returns)
        portfolio_vol = float(np.sqrt(max(w @ covariance @ w, 0.0)))
        if portfolio_vol <= 0:
            return 0.0
        return -(portfolio_return / portfolio_vol)

    objective_fn = {
        "min_variance": min_variance_objective,
        "risk_parity": risk_parity_objective,
        "max_sharpe": max_sharpe_objective,
    }[profile["objective"]]

    result = minimize(objective_fn, x0=x0, method="SLSQP", bounds=bounds, constraints=constraints)
    if not result.success:
        # A tight per-symbol cap can be infeasible for a small universe (e.g. 0.20 cap
        # with only 3 symbols can't sum to 1) — widen just enough to stay feasible
        # rather than failing the whole build over one heuristic bound.
        relaxed_bounds = [(0.0, max(max_weight, 1.0 / n)) for _ in usable]
        result = minimize(objective_fn, x0=x0, method="SLSQP", bounds=relaxed_bounds, constraints=constraints)
        if not result.success:
            raise ValidationAppError(f"Allocation optimization failed to converge: {result.message}")

    weights = {symbol: max(float(weight), 0.0) for symbol, weight in zip(usable, result.x)}
    total = sum(weights.values()) or 1.0
    weights = {symbol: weight / total for symbol, weight in weights.items()}

    w_arr = np.array([weights[symbol] for symbol in usable])
    portfolio_return = float(w_arr @ expected_returns)
    portfolio_vol = float(np.sqrt(max(w_arr @ covariance @ w_arr, 0.0)))

    return {
        "weights": weights,
        "expected_return": portfolio_return,
        "expected_volatility": portfolio_vol,
        "objective": profile["objective"],
    }

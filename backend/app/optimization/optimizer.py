from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from scipy.optimize import minimize
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.db.models.account import Account
from app.db.models.signal import Signal
from app.market_data import price_history_service
from app.optimization.rebalance import RebalancingEngine
from app.optimization.schemas import OptimizationConstraintsInput
from app.performance import alpha_engine
from app.portfolio import crud
from app.predictive.portfolio_risk_forecast import forward_covariance_matrix, monte_carlo_expected_drawdown
from app.predictive.utils import returns_from_prices

DEFAULT_LOOKBACK_DAYS = 90
MIN_PRICES_REQUIRED = 3

# Heuristic, named constants — not fitted values. Adjust as real evaluated history
# accumulates, same spirit as `performance.alpha_engine`'s tier thresholds.
HISTORICAL_TILT_SCALE = 0.05  # max annualized expected-return tilt from a maximally confident ML signal
ML_ENHANCED_TILT_SCALE = 0.15  # larger: ML-enhanced expected returns are signal-driven, not historical-mean-driven
FACTOR_PENALTY_WEIGHT = 5.0

REGIME_RISK_AVERSION = {
    "risk-off": 2.0,
    "rate-shock": 2.5,
    "liquidity-crisis": 3.0,
    "risk-on": 0.5,
    "momentum": 0.6,
    "mean-reversion": 1.0,
}


def _normalize(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    if total == 0:
        return {symbol: 0.0 for symbol in weights}
    return {symbol: value / total for symbol, value in weights.items()}


def _aligned_returns(
    db: Session, symbols: list[str], lookback_days: int = DEFAULT_LOOKBACK_DAYS
) -> tuple[list[str], dict[str, list[float]], list[str]]:
    """Fetches each symbol's real, calendar-dated price history (same source and
    reasoning as Phase 5/6 — `PriceHistory`, not the mock market tick stream) and
    truncates every kept series to the same trailing length so a covariance matrix
    can be built. Symbols with fewer than `MIN_PRICES_REQUIRED` ingested prices are
    excluded rather than blocking the whole optimization run."""
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=lookback_days)

    raw: dict[str, list[float]] = {}
    excluded: list[str] = []
    for symbol in symbols:
        series = price_history_service.get_price_series(db, symbol, start=start, end=end)
        prices = [point.close_price for point in series.points]
        if len(prices) < MIN_PRICES_REQUIRED:
            excluded.append(symbol)
            continue
        raw[symbol] = returns_from_prices(prices).tolist()

    if not raw:
        return [], {}, excluded

    min_length = min(len(series) for series in raw.values())
    aligned = {symbol: series[-min_length:] for symbol, series in raw.items()}
    return list(aligned.keys()), aligned, excluded


def _expected_returns(
    symbols: list[str], returns_by_symbol: dict[str, list[float]], latest_signal_by_symbol: dict[str, Signal | None]
) -> dict[str, float]:
    """Historical annualized mean return, tilted by the latest signal's ML
    directional call. A documented, simple expected-return model — not a fitted
    forecast — consistent with this codebase's other rule-based rolling metrics."""
    expected: dict[str, float] = {}
    for symbol in symbols:
        historical_mean = float(np.mean(returns_by_symbol[symbol])) * 252
        signal = latest_signal_by_symbol.get(symbol)
        tilt = 0.0
        if signal is not None and signal.ml_prob_up is not None:
            tilt = (signal.ml_prob_up - 0.5) * 2 * HISTORICAL_TILT_SCALE
        expected[symbol] = historical_mean + tilt
    return expected


def _ml_expected_returns(
    symbols: list[str], latest_signal_by_symbol: dict[str, Signal | None], alpha_scores: dict[str, float | None]
) -> dict[str, float]:
    """Signal-only expected returns for the `ml_enhanced` method: no historical
    mean-reversion assumption at all, just the ML classifier's directional call,
    scaled up by that asset's own rolling alpha score as a confidence multiplier."""
    expected: dict[str, float] = {}
    for symbol in symbols:
        signal = latest_signal_by_symbol.get(symbol)
        if signal is None or signal.ml_prob_up is None:
            expected[symbol] = 0.0
            continue
        base_tilt = (signal.ml_prob_up - 0.5) * 2 * ML_ENHANCED_TILT_SCALE
        confidence = 1.0 + max(alpha_scores.get(symbol) or 0.0, 0.0)
        expected[symbol] = base_tilt * confidence
    return expected


def _dominant_regime(latest_signal_by_symbol: dict[str, Signal | None]) -> str | None:
    counts: dict[str, int] = {}
    for signal in latest_signal_by_symbol.values():
        if signal is not None and signal.regime:
            counts[signal.regime] = counts.get(signal.regime, 0) + 1
    return max(counts, key=counts.get) if counts else None


def _regime_risk_aversion(regime_context: str | None) -> tuple[float, str]:
    if regime_context is None:
        return 1.0, "No regime context available yet; using neutral risk aversion."
    multiplier = REGIME_RISK_AVERSION.get(regime_context, 1.0)
    if multiplier > 1.0:
        note = (
            f"'{regime_context}' regime detected; risk aversion increased to {multiplier:.1f}x "
            "to favor capital preservation."
        )
    elif multiplier < 1.0:
        note = (
            f"'{regime_context}' regime detected; risk aversion reduced to {multiplier:.1f}x "
            "to favor expected-return capture."
        )
    else:
        note = f"'{regime_context}' regime detected; using neutral risk aversion."
    return multiplier, note


def _build_bounds_and_constraints(
    symbols: list[str],
    constraints: OptimizationConstraintsInput,
    current_w_arr: np.ndarray,
    sector_of: dict[str, str],
) -> tuple[list[tuple[float, float]], list[dict]]:
    max_weight = constraints.max_weight if constraints.max_weight is not None else 1.0
    bounds = [(0.0, max_weight) for _ in symbols]

    target_sum = 1.0 - constraints.cash_buffer
    scipy_constraints: list[dict] = [{"type": "eq", "fun": lambda w, t=target_sum: np.sum(w) - t}]

    if constraints.sector_caps:
        for sector, cap in constraints.sector_caps.items():
            indices = [i for i, symbol in enumerate(symbols) if sector_of.get(symbol) == sector]
            if not indices:
                continue
            scipy_constraints.append({"type": "ineq", "fun": (lambda w, idx=indices, c=cap: c - np.sum(w[idx]))})

    if constraints.turnover_limit is not None:
        def turnover_constraint(w: np.ndarray, cw=current_w_arr, limit=constraints.turnover_limit) -> float:
            return limit - float(np.sum(np.abs(w - cw)))

        scipy_constraints.append({"type": "ineq", "fun": turnover_constraint})

    return bounds, scipy_constraints


def _run_scipy(
    objective_fn,
    symbols: list[str],
    bounds,
    base_constraints: list[dict],
    risk_target: float | None,
    covariance: np.ndarray,
    x0: np.ndarray,
) -> tuple[np.ndarray, bool | None]:

    constraints_with_risk = list(base_constraints)
    if risk_target is not None:
        def risk_constraint(w: np.ndarray, cov=covariance, rt=risk_target) -> float:
            return rt - float(np.sqrt(max(w @ cov @ w, 0.0)) * np.sqrt(252))

        constraints_with_risk.append({"type": "ineq", "fun": risk_constraint})

    result = minimize(objective_fn, x0=x0, method="SLSQP", bounds=bounds, constraints=constraints_with_risk)
    if result.success:
        return result.x, (True if risk_target is not None else None)

    if risk_target is not None:
        # The risk target is advisory, not a hard blocker — retry without it rather
        # than failing the whole optimization over one infeasible constraint.
        fallback = minimize(objective_fn, x0=x0, method="SLSQP", bounds=bounds, constraints=base_constraints)
        if fallback.success:
            return fallback.x, False

    raise ValidationAppError(f"Optimization failed to converge: {result.message}")


class OptimizerCore:
    """Computes optimal portfolio weights for one account using one of five
    methods, combining current positions, signal-derived expected returns,
    forward volatility/covariance, factor exposures, alpha scores, and regime
    context — never fabricating a result when there isn't enough persisted data,
    matching every other pipeline in this codebase."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.rebalancer = RebalancingEngine()

    def run(self, account: Account, method: str, constraints: OptimizationConstraintsInput) -> dict[str, Any]:
        positions = crud.list_positions(self.db, account.id)
        position_weights = {
            position.instrument.symbol: position.quantity * position.avg_cost
            for position in positions
            if position.quantity * position.avg_cost != 0
        }
        sector_of = {
            position.instrument.symbol: position.instrument.sector or "Unclassified" for position in positions
        }
        portfolio_value = sum(position_weights.values())

        if not position_weights:
            return self._empty_result(method, constraints, notes=["No open positions to optimize."])

        current_weights_all = _normalize(position_weights)
        usable_symbols, returns_by_symbol, excluded_no_history = _aligned_returns(
            self.db, list(position_weights.keys())
        )

        if not usable_symbols:
            return self._empty_result(
                method,
                constraints,
                notes=[
                    "No held asset has enough ingested price history yet to optimize "
                    f"(excluded: {', '.join(excluded_no_history)})."
                ],
                current_weights=current_weights_all,
            )

        current_weights_subset = {symbol: current_weights_all.get(symbol, 0.0) for symbol in usable_symbols}
        subset_total = sum(current_weights_subset.values()) or 1.0
        current_weights_subset = {symbol: value / subset_total for symbol, value in current_weights_subset.items()}

        latest_signal_by_symbol = self._latest_signals(account, usable_symbols)
        alpha_scores = {
            symbol: alpha_engine.compute_alpha_score(self.db, account.user_id, account.id, symbol)["alpha_1d"]
            for symbol in usable_symbols
        }
        regime_context = _dominant_regime(latest_signal_by_symbol)
        factor_betas = {
            symbol: (signal.factor_drift or {}).get("market", {}).get("current_beta")
            for symbol, signal in latest_signal_by_symbol.items()
            if signal is not None
        }

        if len(usable_symbols) == 1:
            optimal_weights, risk_metrics = self._single_asset_result(
                usable_symbols[0], returns_by_symbol, constraints
            )
            regime_adjustment = None
            factor_adjustment = None
        else:
            optimal_weights, risk_metrics, regime_adjustment, factor_adjustment = self._optimize(
                method, usable_symbols, returns_by_symbol, current_weights_subset, constraints,
                latest_signal_by_symbol, alpha_scores, regime_context, factor_betas, sector_of,
            )

        available_betas = {symbol: beta for symbol, beta in factor_betas.items() if beta is not None}
        portfolio_beta = (
            sum(optimal_weights.get(symbol, 0.0) * beta for symbol, beta in available_betas.items())
            if available_betas
            else None
        )

        rebalance = self.rebalancer.compute_plan(current_weights_all, optimal_weights, portfolio_value)

        notes: list[str] = []
        if excluded_no_history:
            notes.append(
                f"Excluded from the optimized universe (no usable price history): {', '.join(excluded_no_history)}."
            )

        rationale = {
            "method": method,
            "regime_adjustment": regime_adjustment,
            "factor_adjustment": factor_adjustment,
            "constraints_applied": constraints.model_dump(),
            "notes": notes,
            "current_weights": current_weights_all,
            "factor_exposures": {"market": portfolio_beta} if portfolio_beta is not None else {},
            "alpha_scores": alpha_scores,
            "regime_context": regime_context,
            "symbols_used": usable_symbols,
            "symbols_excluded": excluded_no_history,
            "rebalance": rebalance,
        }

        return {"optimal_weights": optimal_weights, "risk_metrics": risk_metrics, "rationale": rationale}

    def _latest_signals(self, account: Account, symbols: list[str]) -> dict[str, Signal | None]:
        result: dict[str, Signal | None] = {}
        for symbol in symbols:
            result[symbol] = self.db.scalar(
                select(Signal)
                .where(Signal.portfolio_id == account.id, Signal.user_id == account.user_id, Signal.asset == symbol)
                .order_by(Signal.date.desc())
                .limit(1)
            )
        return result

    def _single_asset_result(
        self, symbol: str, returns_by_symbol: dict[str, list[float]], constraints: OptimizationConstraintsInput
    ) -> tuple[dict[str, float], dict[str, Any]]:
        optimal_weights = {symbol: 1.0 - constraints.cash_buffer}
        forward = forward_covariance_matrix({symbol: returns_by_symbol[symbol]})
        drawdown_result = monte_carlo_expected_drawdown(forward["forward_covariance"], [symbol], optimal_weights)
        risk_metrics = {
            "expected_return": float(np.mean(returns_by_symbol[symbol])) * 252,
            "expected_volatility": forward["forward_volatility"][symbol],
            "sharpe_ratio": None,
            "expected_drawdown": drawdown_result["expected_drawdown"],
            "worst_case_drawdown_95pct": drawdown_result["worst_case_drawdown_95pct"],
            "risk_target": constraints.risk_target,
            "risk_target_met": None,
        }
        return optimal_weights, risk_metrics

    def _optimize(
        self,
        method: str,
        symbols: list[str],
        returns_by_symbol: dict[str, list[float]],
        current_weights: dict[str, float],
        constraints: OptimizationConstraintsInput,
        latest_signal_by_symbol: dict[str, Signal | None],
        alpha_scores: dict[str, float | None],
        regime_context: str | None,
        factor_betas: dict[str, float | None],
        sector_of: dict[str, str],
    ) -> tuple[dict[str, float], dict[str, Any], str | None, str | None]:
        forward = forward_covariance_matrix(returns_by_symbol)
        covariance = np.array(forward["forward_covariance"])

        if method == "ml_enhanced":
            expected_returns_map = _ml_expected_returns(symbols, latest_signal_by_symbol, alpha_scores)
        else:
            expected_returns_map = _expected_returns(symbols, returns_by_symbol, latest_signal_by_symbol)
        expected_returns = np.array([expected_returns_map[symbol] for symbol in symbols])

        betas_arr = np.array([factor_betas.get(symbol) or 0.0 for symbol in symbols])
        current_w_arr = np.array([current_weights.get(symbol, 0.0) for symbol in symbols])

        bounds, base_constraints = _build_bounds_and_constraints(symbols, constraints, current_w_arr, sector_of)

        risk_aversion = 1.0
        regime_adjustment: str | None = None
        if method == "regime_aware":
            risk_aversion, regime_adjustment = _regime_risk_aversion(regime_context)

        target_beta = constraints.target_market_beta if constraints.target_market_beta is not None else 1.0
        factor_adjustment: str | None = None

        def mean_variance_objective(w: np.ndarray) -> float:
            variance = float(w @ covariance @ w)
            portfolio_return = float(w @ expected_returns)
            value = risk_aversion * variance - portfolio_return
            if method == "factor_aware":
                net_beta = float(w @ betas_arr)
                value += FACTOR_PENALTY_WEIGHT * (net_beta - target_beta) ** 2
            return value

        def risk_parity_objective(w: np.ndarray) -> float:
            portfolio_variance = float(w @ covariance @ w)
            if portfolio_variance <= 0:
                return 0.0
            marginal_contribution = covariance @ w
            risk_contributions = w * marginal_contribution / portfolio_variance
            target = np.mean(risk_contributions)
            return float(np.sum((risk_contributions - target) ** 2))

        objective_fn = risk_parity_objective if method == "risk_parity" else mean_variance_objective

        # Start from current holdings (rescaled to the target sum and clipped into
        # bounds) rather than a uniform guess — a much better starting point when a
        # turnover limit is tightly constraining how far the solution can move.
        target_sum = 1.0 - constraints.cash_buffer
        current_sum = float(current_w_arr.sum())
        x0 = (current_w_arr / current_sum * target_sum) if current_sum > 0 else np.repeat(target_sum / len(symbols), len(symbols))
        x0 = np.array([np.clip(value, lower, upper) for value, (lower, upper) in zip(x0, bounds)])

        weights_arr, risk_target_met = _run_scipy(
            objective_fn, symbols, bounds, base_constraints, constraints.risk_target, covariance, x0
        )
        optimal_weights = dict(zip(symbols, weights_arr.tolist()))

        portfolio_return = float(weights_arr @ expected_returns)
        portfolio_vol = float(np.sqrt(max(weights_arr @ covariance @ weights_arr, 0.0)) * np.sqrt(252))
        sharpe = portfolio_return / portfolio_vol if portfolio_vol > 0 else 0.0

        drawdown_result = monte_carlo_expected_drawdown(forward["forward_covariance"], symbols, optimal_weights)

        if method == "factor_aware":
            net_beta = float(weights_arr @ betas_arr)
            factor_adjustment = f"Net market beta targeted at {target_beta:.2f}; achieved {net_beta:.2f}."

        risk_metrics = {
            "expected_return": portfolio_return,
            "expected_volatility": portfolio_vol,
            "sharpe_ratio": sharpe,
            "expected_drawdown": drawdown_result["expected_drawdown"],
            "worst_case_drawdown_95pct": drawdown_result["worst_case_drawdown_95pct"],
            "risk_target": constraints.risk_target,
            "risk_target_met": risk_target_met,
        }

        return optimal_weights, risk_metrics, regime_adjustment, factor_adjustment

    def _empty_result(
        self,
        method: str,
        constraints: OptimizationConstraintsInput,
        notes: list[str],
        current_weights: dict[str, float] | None = None,
    ) -> dict[str, Any]:
        return {
            "optimal_weights": {},
            "risk_metrics": {
                "expected_return": None,
                "expected_volatility": None,
                "sharpe_ratio": None,
                "expected_drawdown": None,
                "worst_case_drawdown_95pct": None,
                "risk_target": constraints.risk_target,
                "risk_target_met": None,
            },
            "rationale": {
                "method": method,
                "regime_adjustment": None,
                "factor_adjustment": None,
                "constraints_applied": constraints.model_dump(),
                "notes": notes,
                "current_weights": current_weights or {},
                "factor_exposures": {},
                "alpha_scores": {},
                "regime_context": None,
                "symbols_used": [],
                "symbols_excluded": [],
                "rebalance": {
                    "trades": [],
                    "turnover": 0.0,
                    "estimated_cost": 0.0,
                    "cost_bps_assumption": RebalancingEngine.DEFAULT_COST_BPS,
                    "portfolio_value": 0.0,
                },
            },
        }

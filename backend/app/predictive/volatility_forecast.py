import numpy as np
from scipy.optimize import minimize

from app.core.exceptions import ValidationAppError


def ewma_volatility(returns: list[float], lambda_: float = 0.94, periods_per_year: int = 252) -> list[float]:
    """RiskMetrics-style exponentially weighted volatility, annualized."""
    returns_arr = np.asarray(returns, dtype=float)
    if len(returns_arr) < 1:
        raise ValidationAppError("At least one return is required for EWMA volatility")

    variances = np.zeros(len(returns_arr))
    variances[0] = returns_arr[0] ** 2
    for t in range(1, len(returns_arr)):
        variances[t] = lambda_ * variances[t - 1] + (1 - lambda_) * returns_arr[t - 1] ** 2

    return [float(np.sqrt(v * periods_per_year)) for v in variances]


def rolling_realized_volatility(returns: list[float], window: int = 20, periods_per_year: int = 252) -> list[float]:
    returns_arr = np.asarray(returns, dtype=float)
    if len(returns_arr) < window:
        raise ValidationAppError(f"Need at least {window} returns for a {window}-period rolling volatility")

    result = []
    for i in range(window, len(returns_arr) + 1):
        window_returns = returns_arr[i - window : i]
        result.append(float(np.std(window_returns, ddof=1) * np.sqrt(periods_per_year)))
    return result


def detect_volatility_spike(rolling_series: list[float], multiplier: float = 1.5) -> tuple[bool, str | None]:
    if len(rolling_series) < 2:
        return False, None

    history = rolling_series[:-1]
    latest = rolling_series[-1]
    baseline = float(np.median(history))
    if baseline > 0 and latest > multiplier * baseline:
        return True, f"Latest volatility {latest:.1%} is {latest / baseline:.1f}x the recent median ({baseline:.1%})"
    return False, None


def _garch_variance_series(params: np.ndarray, returns: np.ndarray) -> np.ndarray:
    omega, alpha, beta = params
    n = len(returns)
    sigma2 = np.zeros(n)
    sigma2[0] = np.var(returns)
    for t in range(1, n):
        sigma2[t] = omega + alpha * returns[t - 1] ** 2 + beta * sigma2[t - 1]
    return sigma2


def _garch_neg_log_likelihood(params: np.ndarray, returns: np.ndarray) -> float:
    omega, alpha, beta = params
    sigma2 = np.maximum(_garch_variance_series(params, returns), 1e-12)
    ll = -0.5 * np.sum(np.log(2 * np.pi) + np.log(sigma2) + returns**2 / sigma2)
    # Soft penalty (rather than a hard SLSQP constraint) for the stationarity condition
    # alpha+beta<1 — empirically far more robust to converge across varied return series.
    penalty = 1e6 * max(0.0, alpha + beta - 0.999) ** 2
    return -ll + penalty


def fit_garch(returns: list[float]) -> dict:
    """Fit a GARCH(1,1) model by maximum likelihood: sigma_t^2 = omega + alpha*r_{t-1}^2 + beta*sigma_{t-1}^2."""
    demeaned = np.asarray(returns, dtype=float) - np.mean(returns)
    if len(demeaned) < 20:
        raise ValidationAppError("GARCH fitting requires at least 20 return observations")

    x0 = np.array([np.var(demeaned) * 0.1, 0.1, 0.8])
    bounds = [(1e-10, None), (0.0, 1.0), (0.0, 1.0)]

    result = minimize(_garch_neg_log_likelihood, x0, args=(demeaned,), method="L-BFGS-B", bounds=bounds)
    if not result.success:
        raise ValidationAppError(f"GARCH fitting failed to converge: {result.message}")

    omega, alpha, beta = result.x
    sigma2 = _garch_variance_series(result.x, demeaned)
    return {
        "omega": float(omega),
        "alpha": float(alpha),
        "beta": float(beta),
        "conditional_variance": sigma2.tolist(),
    }


def forecast_garch(returns: list[float], fit: dict, horizon: int = 5, periods_per_year: int = 252) -> list[float]:
    """Annualized GARCH(1,1) volatility forecast — matches `ewma_volatility`/
    `rolling_realized_volatility`'s annualization convention so all volatility
    figures in the app are directly comparable."""
    omega, alpha, beta = fit["omega"], fit["alpha"], fit["beta"]
    demeaned = np.asarray(returns, dtype=float) - np.mean(returns)
    last_sigma2 = fit["conditional_variance"][-1]
    last_r2 = float(demeaned[-1] ** 2)

    forecasts = []
    sigma2_h = omega + alpha * last_r2 + beta * last_sigma2
    forecasts.append(sigma2_h)
    for _ in range(2, horizon + 1):
        sigma2_h = omega + (alpha + beta) * sigma2_h
        forecasts.append(sigma2_h)

    return [float(np.sqrt(max(v, 0.0) * periods_per_year)) for v in forecasts]


def _egarch_log_variance_series(params: np.ndarray, returns: np.ndarray) -> np.ndarray:
    omega, alpha, gamma, beta = params
    n = len(returns)
    log_sigma2 = np.zeros(n)
    log_sigma2[0] = np.log(np.var(returns) + 1e-12)
    sqrt_2_over_pi = np.sqrt(2 / np.pi)
    for t in range(1, n):
        # Clip to keep exp() well within float64 range during optimizer exploration of the parameter
        # space (the converged fit never approaches this bound in practice).
        clipped_prev = min(log_sigma2[t - 1], 50.0)
        sigma_prev = np.sqrt(np.exp(clipped_prev))
        z_prev = returns[t - 1] / sigma_prev if sigma_prev > 1e-12 else 0.0
        log_sigma2[t] = np.clip(
            omega + beta * clipped_prev + alpha * (abs(z_prev) - sqrt_2_over_pi) + gamma * z_prev, -50.0, 50.0
        )
    return log_sigma2


def _egarch_neg_log_likelihood(params: np.ndarray, returns: np.ndarray) -> float:
    log_sigma2 = _egarch_log_variance_series(params, returns)
    sigma2 = np.maximum(np.exp(log_sigma2), 1e-12)
    ll = -0.5 * np.sum(np.log(2 * np.pi) + np.log(sigma2) + returns**2 / sigma2)
    return -ll


def fit_egarch(returns: list[float]) -> dict:
    """Fit an EGARCH(1,1) model, capturing asymmetric ("leverage") volatility response to positive vs
    negative returns via the gamma term: log(sigma_t^2) = omega + beta*log(sigma_{t-1}^2) +
    alpha*(|z_{t-1}| - E|z|) + gamma*z_{t-1}."""
    demeaned = np.asarray(returns, dtype=float) - np.mean(returns)
    if len(demeaned) < 20:
        raise ValidationAppError("EGARCH fitting requires at least 20 return observations")

    x0 = np.array([np.log(np.var(demeaned) + 1e-8) * 0.1, 0.1, -0.05, 0.85])
    bounds = [(-10.0, 5.0), (0.0, 1.0), (-1.0, 1.0), (-0.999, 0.999)]

    result = minimize(_egarch_neg_log_likelihood, x0, args=(demeaned,), method="L-BFGS-B", bounds=bounds)
    if not result.success:
        raise ValidationAppError(f"EGARCH fitting failed to converge: {result.message}")

    omega, alpha, gamma, beta = result.x
    log_sigma2 = _egarch_log_variance_series(result.x, demeaned)
    return {
        "omega": float(omega),
        "alpha": float(alpha),
        "gamma": float(gamma),
        "beta": float(beta),
        "conditional_variance": np.exp(log_sigma2).tolist(),
    }


def forecast_egarch(returns: list[float], fit: dict, horizon: int = 5, periods_per_year: int = 252) -> list[float]:
    """Annualized EGARCH(1,1) volatility forecast — see `forecast_garch` for why."""
    omega, alpha, gamma, beta = fit["omega"], fit["alpha"], fit["gamma"], fit["beta"]
    demeaned = np.asarray(returns, dtype=float) - np.mean(returns)
    last_sigma2 = fit["conditional_variance"][-1]
    last_sigma = np.sqrt(last_sigma2)
    last_log_sigma2 = float(np.log(max(last_sigma2, 1e-12)))
    z_last = float(demeaned[-1] / last_sigma) if last_sigma > 1e-12 else 0.0
    sqrt_2_over_pi = np.sqrt(2 / np.pi)

    forecasts = []
    log_sigma2_h = np.clip(
        omega + beta * last_log_sigma2 + alpha * (abs(z_last) - sqrt_2_over_pi) + gamma * z_last, -50.0, 50.0
    )
    forecasts.append(log_sigma2_h)
    for _ in range(2, horizon + 1):
        log_sigma2_h = np.clip(omega + beta * log_sigma2_h, -50.0, 50.0)
        forecasts.append(log_sigma2_h)

    return [float(np.sqrt(np.exp(v) * periods_per_year)) for v in forecasts]

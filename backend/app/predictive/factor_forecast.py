import numpy as np

from app.core.exceptions import ValidationAppError


def rolling_betas(instrument_returns: list[float], factor_returns: list[float], window: int = 20) -> list[float]:
    if len(instrument_returns) != len(factor_returns):
        raise ValidationAppError("Instrument and factor return series must have the same length")

    instrument_arr = np.asarray(instrument_returns, dtype=float)
    factor_arr = np.asarray(factor_returns, dtype=float)
    n = len(instrument_arr)
    if n < window + 1:
        raise ValidationAppError(f"Need at least {window + 1} observations for rolling beta")

    betas = []
    for end in range(window, n + 1):
        inst_window = instrument_arr[end - window : end]
        fac_window = factor_arr[end - window : end]
        fac_var = np.var(fac_window, ddof=1)
        beta = float(np.cov(inst_window, fac_window)[0, 1] / fac_var) if fac_var > 0 else 0.0
        betas.append(beta)
    return betas


def forecast_beta_drift(betas: list[float], horizon: int = 5) -> dict:
    if len(betas) < 3:
        raise ValidationAppError("Need at least 3 rolling beta estimates to forecast drift")

    x = np.arange(len(betas))
    slope, intercept = np.polyfit(x, betas, 1)
    forecast_x = np.arange(len(betas), len(betas) + horizon)
    forecast = (slope * forecast_x + intercept).tolist()

    recent = betas[-10:] if len(betas) >= 10 else betas
    recent_std = float(np.std(recent, ddof=1)) if len(recent) > 1 else 0.0
    drift_score = abs(slope * horizon) / recent_std if recent_std > 0 else 0.0

    return {
        "current_beta": float(betas[-1]),
        "slope_per_period": float(slope),
        "forecast": forecast,
        "drift_score": float(drift_score),
        "drift_warning": bool(drift_score > 1.5),
    }


def pca_factors(returns_by_symbol: dict[str, list[float]], num_components: int = 3) -> dict:
    lengths = {len(v) for v in returns_by_symbol.values()}
    if len(lengths) != 1:
        raise ValidationAppError("All return series must have the same length")
    if lengths.pop() < 3:
        raise ValidationAppError("Need at least 3 periods for PCA")

    symbols = list(returns_by_symbol.keys())
    matrix = np.array([returns_by_symbol[s] for s in symbols], dtype=float).T  # periods x symbols

    mean = matrix.mean(axis=0)
    std = matrix.std(axis=0, ddof=1)
    std[std == 0] = 1.0
    standardized = (matrix - mean) / std

    u, s, vt = np.linalg.svd(standardized, full_matrices=False)
    num_components = min(num_components, vt.shape[0])

    explained_variance = (s**2) / (matrix.shape[0] - 1)
    total_variance = explained_variance.sum()
    explained_variance_ratio = explained_variance / total_variance if total_variance > 0 else explained_variance

    loadings = vt[:num_components]
    scores = u[:, :num_components] * s[:num_components]

    return {
        "symbols": symbols,
        "components": [f"PC{i + 1}" for i in range(num_components)],
        "loadings": loadings.tolist(),
        "explained_variance_ratio": explained_variance_ratio[:num_components].tolist(),
        "scores": scores.tolist(),
    }

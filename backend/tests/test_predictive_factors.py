import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.predictive import factor_forecast as ff


def test_rolling_betas_recovers_known_relationship():
    rng = np.random.default_rng(1)
    factor_returns = rng.normal(0, 0.01, 60).tolist()
    instrument_returns = [1.5 * f for f in factor_returns]

    betas = ff.rolling_betas(instrument_returns, factor_returns, window=20)

    assert all(b == pytest.approx(1.5, abs=1e-6) for b in betas)


def test_rolling_betas_requires_equal_length_series():
    with pytest.raises(ValidationAppError):
        ff.rolling_betas([0.01, 0.02], [0.01], window=1)


def test_forecast_beta_drift_detects_trending_beta():
    betas = [1.0 + 0.05 * i for i in range(20)]

    drift = ff.forecast_beta_drift(betas, horizon=5)

    assert drift["slope_per_period"] == pytest.approx(0.05, abs=1e-6)
    assert drift["drift_warning"] is True
    assert len(drift["forecast"]) == 5


def test_forecast_beta_drift_stable_beta_no_warning():
    betas = [1.0] * 20
    drift = ff.forecast_beta_drift(betas, horizon=5)
    assert drift["slope_per_period"] == pytest.approx(0.0, abs=1e-6)
    assert drift["drift_warning"] is False


def test_pca_factors_explained_variance_sums_to_one_with_full_components():
    rng = np.random.default_rng(6)
    returns_by_symbol = {
        "A": rng.normal(0, 0.01, 30).tolist(),
        "B": rng.normal(0, 0.01, 30).tolist(),
        "C": rng.normal(0, 0.01, 30).tolist(),
    }

    result = ff.pca_factors(returns_by_symbol, num_components=3)

    assert result["symbols"] == ["A", "B", "C"]
    assert len(result["components"]) == 3
    assert sum(result["explained_variance_ratio"]) == pytest.approx(1.0, abs=1e-6)


def test_pca_factors_requires_equal_length_series():
    with pytest.raises(ValidationAppError):
        ff.pca_factors({"A": [0.01, 0.02], "B": [0.01]})

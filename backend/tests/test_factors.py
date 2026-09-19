import numpy as np
import pandas as pd
import pytest

from app.analytics import factors
from app.core.exceptions import ValidationAppError


def test_generate_synthetic_factor_returns_shape():
    result = factors.generate_synthetic_factor_returns(50, ["market", "size"], seed=1)
    assert list(result.columns) == ["market", "size"]
    assert len(result) == 50


def test_compute_instrument_betas_recovers_known_coefficients():
    rng = np.random.default_rng(0)
    num_periods = 200
    factor_returns = pd.DataFrame({"market": rng.normal(0, 0.01, num_periods), "size": rng.normal(0, 0.01, num_periods)})

    true_alpha = 0.001
    true_betas = np.array([1.2, -0.4])
    noise = rng.normal(0, 0.0005, num_periods)
    instrument_returns = true_alpha + factor_returns.to_numpy() @ true_betas + noise

    betas = factors.compute_instrument_betas(instrument_returns.tolist(), factor_returns, method="ols")

    assert betas["alpha"] == pytest.approx(true_alpha, abs=0.001)
    assert betas["market"] == pytest.approx(true_betas[0], abs=0.05)
    assert betas["size"] == pytest.approx(true_betas[1], abs=0.05)


def test_compute_instrument_betas_requires_enough_observations():
    factor_returns = pd.DataFrame({"market": [0.01, 0.02], "size": [0.01, -0.01]})
    with pytest.raises(ValidationAppError):
        factors.compute_instrument_betas([0.01, 0.02], factor_returns)


def test_compute_portfolio_exposures_weights_correctly():
    instrument_betas = {
        "AAPL": {"alpha": 0.0, "market": 1.0, "size": 0.5},
        "MSFT": {"alpha": 0.0, "market": 0.8, "size": -0.2},
    }
    weights = {"AAPL": 60.0, "MSFT": 40.0}

    exposures = factors.compute_portfolio_exposures(instrument_betas, weights)

    assert exposures["market"] == pytest.approx(0.6 * 1.0 + 0.4 * 0.8)
    assert exposures["size"] == pytest.approx(0.6 * 0.5 + 0.4 * -0.2)


def test_compute_factor_correlation_shape():
    factor_returns = pd.DataFrame({"market": [0.01, 0.02, -0.01, 0.03], "size": [0.02, 0.01, -0.02, 0.04]})
    result = factors.compute_factor_correlation(factor_returns)
    assert result["symbols"] == ["market", "size"]
    assert result["matrix"][0][0] == pytest.approx(1.0)

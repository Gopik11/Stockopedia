import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.predictive import portfolio_risk_forecast as prf


def _synthetic_returns(n: int = 60, seed: int = 1) -> list[float]:
    rng = np.random.default_rng(seed)
    return rng.normal(0, 0.01, n).tolist()


def test_forward_covariance_matrix_diagonal_matches_forward_vol():
    returns_by_symbol = {"A": _synthetic_returns(60, 1), "B": _synthetic_returns(60, 2)}
    result = prf.forward_covariance_matrix(returns_by_symbol)

    cov = np.array(result["forward_covariance"])
    assert cov.shape == (2, 2)
    for i, symbol in enumerate(result["symbols"]):
        expected_period_var = (result["forward_volatility"][symbol] / np.sqrt(252)) ** 2
        assert cov[i, i] == pytest.approx(expected_period_var, rel=1e-6)


def test_forward_covariance_requires_equal_length_series():
    with pytest.raises(ValidationAppError):
        prf.forward_covariance_matrix({"A": [0.01, 0.02], "B": [0.01]})


def test_forward_portfolio_volatility_positive():
    returns_by_symbol = {"A": _synthetic_returns(60, 3), "B": _synthetic_returns(60, 4)}
    forward = prf.forward_covariance_matrix(returns_by_symbol)
    vol = prf.forward_portfolio_volatility(forward["forward_covariance"], forward["symbols"], {"A": 0.6, "B": 0.4})
    assert vol > 0


def test_forward_portfolio_volatility_requires_positive_weight():
    returns_by_symbol = {"A": _synthetic_returns(60, 5)}
    forward = prf.forward_covariance_matrix(returns_by_symbol)
    with pytest.raises(ValidationAppError):
        prf.forward_portfolio_volatility(forward["forward_covariance"], forward["symbols"], {"A": 0.0})


def test_monte_carlo_expected_drawdown_is_non_positive_and_ordered():
    returns_by_symbol = {"A": _synthetic_returns(60, 6), "B": _synthetic_returns(60, 7)}
    forward = prf.forward_covariance_matrix(returns_by_symbol)

    result = prf.monte_carlo_expected_drawdown(
        forward["forward_covariance"], forward["symbols"], {"A": 0.5, "B": 0.5}, horizon_days=15, num_simulations=500
    )

    assert result["expected_drawdown"] <= 0
    assert result["worst_case_drawdown_95pct"] <= result["expected_drawdown"]


def test_forward_factor_exposures_shape():
    instrument_returns = {"AAPL": _synthetic_returns(40, 8)}
    factor_returns = {"market": _synthetic_returns(40, 9)}

    result = prf.forward_factor_exposures(instrument_returns, factor_returns, rolling_window=10)

    assert "AAPL" in result
    assert "market" in result["AAPL"]
    assert isinstance(result["AAPL"]["market"], float)

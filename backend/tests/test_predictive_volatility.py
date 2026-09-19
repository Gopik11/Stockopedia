import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.predictive import volatility_forecast as vf


def _synthetic_returns(n: int = 200, seed: int = 1) -> list[float]:
    rng = np.random.default_rng(seed)
    return rng.normal(0, 0.01, n).tolist()


def test_ewma_volatility_length_matches_returns():
    returns = _synthetic_returns(50)
    series = vf.ewma_volatility(returns)
    assert len(series) == len(returns)
    assert all(v >= 0 for v in series)


def test_rolling_realized_volatility_shape():
    returns = _synthetic_returns(50)
    series = vf.rolling_realized_volatility(returns, window=20)
    assert len(series) == len(returns) - 20 + 1


def test_detect_volatility_spike_flags_artificial_spike():
    baseline = [0.10] * 20
    spiked = baseline + [0.50]
    spike, message = vf.detect_volatility_spike(spiked, multiplier=1.5)
    assert spike is True
    assert message is not None


def test_detect_volatility_spike_silent_when_stable():
    stable = [0.10, 0.11, 0.09, 0.10, 0.105]
    spike, message = vf.detect_volatility_spike(stable, multiplier=1.5)
    assert spike is False
    assert message is None


def test_fit_garch_recovers_stationary_parameters():
    returns = _synthetic_returns(300, seed=7)
    fit = vf.fit_garch(returns)
    assert fit["omega"] > 0
    assert 0 <= fit["alpha"] <= 1
    assert 0 <= fit["beta"] <= 1
    assert fit["alpha"] + fit["beta"] < 1
    assert len(fit["conditional_variance"]) == len(returns)


def test_fit_garch_requires_minimum_observations():
    with pytest.raises(ValidationAppError):
        vf.fit_garch(_synthetic_returns(5))


def test_forecast_garch_converges_toward_long_run_variance():
    returns = _synthetic_returns(300, seed=3)
    fit = vf.fit_garch(returns)
    forecast = vf.forecast_garch(returns, fit, horizon=50)
    long_run_vol = float(np.sqrt(fit["omega"] / (1 - fit["alpha"] - fit["beta"]) * 252))
    assert abs(forecast[-1] - long_run_vol) < abs(forecast[0] - long_run_vol) + 1e-6


def test_forecast_garch_is_annualized():
    """`forecast_garch` must return values on the same annualized scale as
    `ewma_volatility`/`rolling_realized_volatility`, not raw daily volatility —
    otherwise it's off by ~sqrt(252) from every other volatility figure in the app."""
    returns = _synthetic_returns(300, seed=5)
    fit = vf.fit_garch(returns)
    daily_forecast = vf.forecast_garch(returns, fit, horizon=1, periods_per_year=1)
    annualized_forecast = vf.forecast_garch(returns, fit, horizon=1)
    assert annualized_forecast[0] == pytest.approx(daily_forecast[0] * np.sqrt(252))


def test_fit_egarch_produces_valid_forecast():
    returns = _synthetic_returns(300, seed=11)
    fit = vf.fit_egarch(returns)
    forecast = vf.forecast_egarch(returns, fit, horizon=10)
    assert len(forecast) == 10
    assert all(v > 0 for v in forecast)


def test_forecast_egarch_is_annualized():
    returns = _synthetic_returns(300, seed=13)
    fit = vf.fit_egarch(returns)
    daily_forecast = vf.forecast_egarch(returns, fit, horizon=1, periods_per_year=1)
    annualized_forecast = vf.forecast_egarch(returns, fit, horizon=1)
    assert annualized_forecast[0] == pytest.approx(daily_forecast[0] * np.sqrt(252))

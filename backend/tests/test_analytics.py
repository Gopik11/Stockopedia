import pytest

from app.analytics import service
from app.core.exceptions import ValidationAppError


def test_calculate_volatility():
    prices = [100, 102, 101, 105, 103]
    volatility = service.calculate_volatility(prices, annualize=False)
    assert volatility > 0


def test_calculate_volatility_annualized_scales_up():
    prices = [100, 102, 101, 105, 103]
    daily = service.calculate_volatility(prices, annualize=False)
    annualized = service.calculate_volatility(prices, annualize=True, periods_per_year=252)
    assert annualized == pytest.approx(daily * (252 ** 0.5))


def test_calculate_max_drawdown():
    prices = [100, 120, 90, 95, 130]
    result = service.calculate_max_drawdown(prices)
    assert result["max_drawdown"] == pytest.approx((90 - 120) / 120)
    assert result["peak_index"] == 1
    assert result["trough_index"] == 2


def test_calculate_correlation_matrix():
    returns = {
        "A": [0.01, 0.02, -0.01, 0.03],
        "B": [0.02, 0.01, -0.02, 0.04],
    }
    result = service.calculate_correlation_matrix(returns)
    assert result["symbols"] == ["A", "B"]
    assert result["matrix"][0][0] == pytest.approx(1.0)


def test_calculate_correlation_matrix_requires_equal_length():
    with pytest.raises(ValidationAppError):
        service.calculate_correlation_matrix({"A": [0.01, 0.02], "B": [0.01]})


def test_calculate_volatility_requires_two_prices():
    with pytest.raises(ValidationAppError):
        service.calculate_volatility([100])

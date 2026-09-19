import numpy as np
import pytest

from app.analytics import optimization
from app.core.exceptions import ValidationAppError

RETURNS = {
    "AAPL": [0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01],
    "MSFT": [0.005, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02],
    "TLT": [-0.002, 0.001, 0.003, -0.001, 0.002, 0.000, 0.001, -0.001],
}


def test_minimize_variance_weights_sum_to_one_and_are_bounded():
    result = optimization.minimize_variance(RETURNS)
    total = sum(result["weights"].values())
    assert total == pytest.approx(1.0, abs=1e-6)
    assert all(w >= -1e-8 for w in result["weights"].values())


def test_minimize_variance_respects_max_weight():
    result = optimization.minimize_variance(RETURNS, max_weight=0.5)
    assert all(w <= 0.5 + 1e-6 for w in result["weights"].values())


def test_minimize_variance_respects_sector_caps():
    sectors = {"AAPL": "Tech", "MSFT": "Tech", "TLT": "Bonds"}
    result = optimization.minimize_variance(RETURNS, sector_caps={"Tech": 0.3}, sectors=sectors)
    tech_weight = result["weights"]["AAPL"] + result["weights"]["MSFT"]
    assert tech_weight <= 0.3 + 1e-6


def test_maximize_sharpe_produces_valid_weights():
    result = optimization.maximize_sharpe(RETURNS)
    total = sum(result["weights"].values())
    assert total == pytest.approx(1.0, abs=1e-6)
    assert isinstance(result["sharpe_ratio"], float)


def test_risk_parity_roughly_equalizes_symmetric_assets():
    symmetric_returns = {
        "A": [0.01, -0.01, 0.02, -0.02, 0.01],
        "B": [0.01, -0.01, 0.02, -0.02, 0.01],
    }
    result = optimization.risk_parity(symmetric_returns)
    assert result["weights"]["A"] == pytest.approx(result["weights"]["B"], abs=0.05)


def test_build_covariance_matrix_requires_equal_length_series():
    with pytest.raises(ValidationAppError):
        optimization.build_covariance_matrix({"A": [0.01, 0.02], "B": [0.01]})

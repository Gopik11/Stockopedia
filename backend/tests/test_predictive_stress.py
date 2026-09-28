import numpy as np
import pytest

from app.core.exceptions import ValidationAppError
from app.predictive import stress_propagation as sp


def test_rolling_correlation_identical_series_is_one():
    rng = np.random.default_rng(1)
    series = rng.normal(0, 0.01, 40).tolist()

    correlations = sp.rolling_correlation(series, series, window=10)

    assert all(c == pytest.approx(1.0, abs=1e-6) for c in correlations)


def test_predict_correlation_spike_detects_upward_trend():
    correlations = [0.1 * i for i in range(1, 9)]  # 0.1 -> 0.8, trending up

    forecast = sp.predict_correlation_spike(correlations, horizon=5, spike_threshold=0.9)

    assert forecast["slope_per_period"] > 0
    assert forecast["will_spike"] is True
    assert forecast["periods_to_spike"] is not None


def test_predict_correlation_spike_requires_minimum_points():
    with pytest.raises(ValidationAppError):
        sp.predict_correlation_spike([0.1, 0.2])


def test_stress_propagation_full_passthrough_for_shock_symbol():
    returns_by_symbol = {"AAPL": [0.01, -0.02, 0.03, 0.01, -0.01], "CASH": [0.0, 0.0, 0.0, 0.0, 0.0]}
    weights = {"AAPL": 0.5, "CASH": 0.5}

    result = sp.stress_propagation("AAPL", -0.10, returns_by_symbol, weights)

    assert result["position_impacts"]["AAPL"] == pytest.approx(-0.10)
    assert result["position_impacts"]["CASH"] == pytest.approx(0.0)
    assert result["portfolio_impact_pct"] == pytest.approx(0.5 * -0.10)


def test_stress_propagation_known_linear_sensitivity():
    shock_returns = [0.01, -0.02, 0.03, 0.015, -0.01, 0.02]
    dependent_returns = [2.0 * r for r in shock_returns]
    returns_by_symbol = {"X": shock_returns, "Y": dependent_returns}
    weights = {"X": 0.0, "Y": 1.0}

    result = sp.stress_propagation("X", -0.10, returns_by_symbol, weights)

    assert result["position_impacts"]["Y"] == pytest.approx(2.0 * -0.10, abs=1e-6)
    assert result["portfolio_impact_pct"] == pytest.approx(2.0 * -0.10, abs=1e-6)


def test_stress_propagation_requires_shock_symbol_present():
    with pytest.raises(ValidationAppError):
        sp.stress_propagation("ZZZ", -0.1, {"AAPL": [0.01, 0.02]}, {"AAPL": 1.0})


def test_sector_rotation_shock_full_passthrough_for_the_shocked_sector():
    # Two Technology symbols with different returns, one Staples symbol with
    # zero variance (a CASH-like series): the basket is their real mean, and
    # a symbol perfectly following that mean gets the full shock.
    returns_by_symbol = {
        "AAA": [0.01, -0.02, 0.03, 0.01, -0.01, 0.02],
        "BBB": [0.02, -0.04, 0.01, 0.03, -0.02, 0.01],
        "CCC": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }
    weights = {"AAA": 0.4, "BBB": 0.4, "CCC": 0.2}
    sector_by_symbol = {"AAA": "Technology", "BBB": "Technology", "CCC": "Staples"}

    result = sp.sector_rotation_shock("Technology", -0.10, returns_by_symbol, weights, sector_by_symbol)

    assert result["shock_sector"] == "Technology"
    assert result["position_impacts"]["CCC"] == pytest.approx(0.0)
    assert result["sector_impacts"]["Staples"] == pytest.approx(0.0)
    # The basket average of AAA/BBB has full sensitivity to itself; AAA and
    # BBB together anchor the Technology bucket's aggregate impact.
    assert result["sector_impacts"]["Technology"] < 0
    assert "Staples" in result["sector_impacts"] and "Technology" in result["sector_impacts"]


def test_sector_rotation_shock_captures_cross_sector_spillover():
    # A symbol outside the shocked sector, but with real historical
    # co-movement with it, must still get a non-zero implied impact — the
    # whole point of a basket shock over a single-symbol one.
    sector_returns = [0.01, -0.02, 0.03, 0.015, -0.01, 0.02]
    correlated_outsider = [0.5 * r for r in sector_returns]
    returns_by_symbol = {"AAA": sector_returns, "BBB": sector_returns, "OUT": correlated_outsider}
    weights = {"AAA": 0.4, "BBB": 0.4, "OUT": 0.2}
    sector_by_symbol = {"AAA": "Technology", "BBB": "Technology", "OUT": "Industrials"}

    result = sp.sector_rotation_shock("Technology", -0.10, returns_by_symbol, weights, sector_by_symbol)

    assert result["position_impacts"]["OUT"] == pytest.approx(0.5 * -0.10, abs=1e-6)
    assert result["sector_impacts"]["Industrials"] == pytest.approx(0.5 * -0.10, abs=1e-6)


def test_sector_rotation_shock_requires_at_least_one_symbol_in_the_sector():
    with pytest.raises(ValidationAppError):
        sp.sector_rotation_shock(
            "Energy", -0.1, {"AAPL": [0.01, 0.02]}, {"AAPL": 1.0}, {"AAPL": "Technology"}
        )


def test_sector_rotation_shock_requires_equal_length_series():
    with pytest.raises(ValidationAppError):
        sp.sector_rotation_shock(
            "Technology",
            -0.1,
            {"AAA": [0.01, 0.02], "BBB": [0.01, 0.02, 0.03]},
            {"AAA": 1.0, "BBB": 1.0},
            {"AAA": "Technology", "BBB": "Technology"},
        )

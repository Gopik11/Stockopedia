import pytest

from app.analytics import attribution
from app.core.exceptions import ValidationAppError


def test_compute_position_returns():
    returns = attribution.compute_position_returns({"AAPL": 100.0, "MSFT": 200.0}, {"AAPL": 110.0, "MSFT": 190.0})
    assert returns["AAPL"] == pytest.approx(0.10)
    assert returns["MSFT"] == pytest.approx(-0.05)


def test_compute_position_returns_skips_missing_end_price():
    returns = attribution.compute_position_returns({"AAPL": 100.0, "MSFT": 200.0}, {"AAPL": 110.0})
    assert "MSFT" not in returns


def test_compute_contributions_sum_to_portfolio_return():
    weights = {"AAPL": 60.0, "MSFT": 40.0}
    returns = {"AAPL": 0.1, "MSFT": -0.05}

    contributions = attribution.compute_contributions(weights, returns)
    portfolio_return = attribution.compute_portfolio_return(contributions)

    assert contributions["AAPL"] == pytest.approx(0.6 * 0.1)
    assert contributions["MSFT"] == pytest.approx(0.4 * -0.05)
    assert portfolio_return == pytest.approx(0.6 * 0.1 + 0.4 * -0.05)


def test_compute_contributions_requires_positive_total_weight():
    with pytest.raises(ValidationAppError):
        attribution.compute_contributions({"AAPL": 0.0}, {"AAPL": 0.1})


def test_aggregate_by_group_buckets_unclassified():
    contributions = {"AAPL": 0.05, "MSFT": 0.02, "XYZ": 0.01}
    sectors = {"AAPL": "Technology", "MSFT": "Technology"}

    aggregated = attribution.aggregate_by_group(contributions, sectors)

    assert aggregated["Technology"] == pytest.approx(0.07)
    assert aggregated["Unclassified"] == pytest.approx(0.01)


def test_compute_factor_attribution():
    instrument_betas = {"AAPL": {"market": 1.0}, "MSFT": {"market": 0.8}}
    factor_period_returns = {"market": 0.02}
    weights = {"AAPL": 60.0, "MSFT": 40.0}

    result = attribution.compute_factor_attribution(instrument_betas, factor_period_returns, weights)

    expected = 0.6 * 1.0 * 0.02 + 0.4 * 0.8 * 0.02
    assert result["market"] == pytest.approx(expected)

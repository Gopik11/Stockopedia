import numpy as np
import pandas as pd
import pytest

from app.predictive.forecast.features import (
    MIN_HISTORY,
    NUMERIC_FEATURES,
    build_panel,
    classify,
    features_as_of,
    flat_band,
    symbol_features,
    symbol_targets,
)


def _series(n: int, seed: int = 0, start: str = "2018-01-01", drift: float = 0.0004) -> pd.Series:
    rng = np.random.default_rng(seed)
    index = pd.bdate_range(start, periods=n)
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, 0.015, n))), index=index)


def test_feature_at_t_does_not_change_when_a_later_price_is_inserted():
    stock, spy = _series(600, seed=1), _series(600, seed=2)
    as_of = stock.index[400]
    before = symbol_features(stock[stock.index <= as_of], spy[spy.index <= as_of]).loc[as_of]

    # Later prices arrive — including a wild one — and history is recomputed.
    later = stock.copy()
    later.iloc[401] = later.iloc[401] * 3
    after_full = symbol_features(later, spy).loc[as_of]
    pd.testing.assert_series_equal(before[NUMERIC_FEATURES], after_full[NUMERIC_FEATURES])

    # The as-of entry point ignores anything dated after T.
    via_as_of = features_as_of({"AAA": later}, spy, as_of)["AAA"]
    assert via_as_of == pytest.approx({k: float(before[k]) for k in NUMERIC_FEATURES} | {"sector": "Unknown"})


def test_missing_history_returns_null_not_a_filled_number():
    short = _series(MIN_HISTORY - 1, seed=3)
    spy = _series(MIN_HISTORY - 1, seed=4)
    result = features_as_of({"NEW": short}, spy, short.index[-1])
    assert result == {"NEW": None}
    assert build_panel({"NEW": short}, spy).empty


def test_no_close_on_the_as_of_date_is_null():
    stock, spy = _series(400, seed=5), _series(401, seed=6)
    assert features_as_of({"STALE": stock}, spy, spy.index[-1]) == {"STALE": None}


def test_momentum_skips_the_most_recent_month_and_excess_is_versus_spy():
    index = pd.bdate_range("2018-01-01", periods=300)
    stock = pd.Series(np.linspace(100, 200, 300), index=index)
    spy = pd.Series(np.linspace(100, 110, 300), index=index)
    row = symbol_features(stock, spy).iloc[-1]
    assert row["mom_12_1"] == pytest.approx(stock.iloc[-22] / stock.iloc[-253] - 1)
    assert row["rev_1m"] == pytest.approx(stock.iloc[-1] / stock.iloc[-22] - 1)
    expected_excess = (stock.iloc[-1] / stock.iloc[-64] - 1) - (spy.iloc[-1] / spy.iloc[-64] - 1)
    assert row["excess_63"] == pytest.approx(expected_excess)


def test_targets_are_forward_excess_with_label_end_dates():
    index = pd.bdate_range("2020-01-01", periods=30)
    stock = pd.Series(np.linspace(100, 129, 30), index=index)
    spy = pd.Series(np.full(30, 50.0), index=index)
    targets = symbol_targets(stock, spy, horizons=(5,))
    assert targets["excess_5d"].iloc[0] == pytest.approx(105 / 100 - 1)
    assert targets["label_end_5d"].iloc[0] == index[5]
    assert np.isnan(targets["excess_5d"].iloc[-1])


def test_flat_band_scales_with_horizon():
    assert flat_band(21) == pytest.approx(0.01)
    assert flat_band(5) == pytest.approx(0.01 * (5 / 21) ** 0.5)
    assert classify(0.012, 21) == "up"
    assert classify(-0.012, 21) == "down"
    assert classify(0.009, 21) == "flat"

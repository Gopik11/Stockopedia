from datetime import date, timedelta

import numpy as np
import pytest

from app.backtesting.walk_forward import MIN_TRAIN_WINDOW, _summarize, backtest_ml_direction_signal
from app.core.exceptions import ValidationAppError
from app.db.models.price_history import PriceHistory
from app.portfolio import crud


def _ingest_prices(db_session, symbol: str, prices: list[float], end_date: date) -> None:
    instrument = crud.get_or_create_instrument(db_session, symbol)
    n = len(prices)
    for i, price in enumerate(prices):
        price_date = end_date - timedelta(days=n - 1 - i)
        db_session.add(PriceHistory(instrument_id=instrument.id, price_date=price_date, close_price=price))
    db_session.commit()


def test_backtest_never_trains_on_the_day_it_is_predicting(client, db_session, monkeypatch):
    """The one test that actually rules out lookahead bias: every call into
    `ml_signals.train_and_predict_direction` must be trained on a price series
    whose maximum value is the day *before* the one being predicted — never the
    day itself."""
    rng = np.random.default_rng(7)
    prices = (100 * np.cumprod(1 + rng.normal(0.0003, 0.01, 80))).tolist()
    _ingest_prices(db_session, "AAPL", prices, date.today())

    seen_training_windows: list[list[float]] = []

    def fake_train(training_prices, model_type):
        seen_training_windows.append(list(training_prices))
        return {
            "model_type": model_type, "probability_up": 0.6, "probability_down": 0.4,
            "train_accuracy": 0.6, "feature_importances": {},
        }

    monkeypatch.setattr("app.backtesting.walk_forward.ml_signals.train_and_predict_direction", fake_train)

    backtest_ml_direction_signal(db_session, "AAPL")

    assert len(seen_training_windows) > 0
    for i, window in enumerate(seen_training_windows):
        expected_last_price = prices[MIN_TRAIN_WINDOW + i]
        assert window[-1] == pytest.approx(expected_last_price)
        assert len(window) == MIN_TRAIN_WINDOW + i + 1
        # The window must never include the price for the day being predicted.
        predicted_day_price = prices[MIN_TRAIN_WINDOW + i + 1]
        assert predicted_day_price not in window


def test_backtest_with_insufficient_history_is_skipped_not_crashed(db_session):
    result = backtest_ml_direction_signal(db_session, "NOPE")

    assert result["sample_size"] == 0
    assert result["reason"] is not None
    assert result["hit_rate"] is None


def test_backtest_skips_windows_where_the_model_fails_to_converge(db_session, monkeypatch):
    rng = np.random.default_rng(3)
    prices = (100 * np.cumprod(1 + rng.normal(0.0003, 0.01, 60))).tolist()
    _ingest_prices(db_session, "AAPL", prices, date.today())

    def flaky_train(training_prices, model_type):
        raise ValidationAppError("Need both up and down periods in history to train a directional model")

    monkeypatch.setattr("app.backtesting.walk_forward.ml_signals.train_and_predict_direction", flaky_train)

    result = backtest_ml_direction_signal(db_session, "AAPL")

    assert result["sample_size"] == 0
    assert "never converged" in result["reason"]


def test_summarize_computes_hit_rate_and_baselines_correctly():
    predictions = [
        {"date": date(2026, 1, 1), "predicted_up": True, "actual_up": True, "actual_return": 0.01, "correct": True},
        {"date": date(2026, 1, 2), "predicted_up": True, "actual_up": False, "actual_return": -0.02, "correct": False},
        {"date": date(2026, 1, 3), "predicted_up": False, "actual_up": True, "actual_return": 0.03, "correct": False},
        {"date": date(2026, 1, 4), "predicted_up": False, "actual_up": False, "actual_return": -0.01, "correct": True},
    ]

    result = _summarize("AAPL", predictions)

    assert result["sample_size"] == 4
    assert result["hit_rate"] == pytest.approx(0.5)
    # days 1 and 3 were actually up, 2 and 4 were down -> "always predict up" baseline hits 2/4 = 0.5
    assert result["baseline_always_up_hit_rate"] == pytest.approx(0.5)
    assert result["beats_always_up_baseline"] is False  # tied, not beaten (strict >)
    assert result["beats_random_baseline"] is False  # 0.5 is not > 0.5
    # precision: predicted up on day 1,2 -> 1 true positive (day1), 1 false positive (day2)
    assert result["precision"] == pytest.approx(0.5)
    # recall: actual up on day1,3 -> 1 true positive (day1), 1 false negative (day3)
    assert result["recall"] == pytest.approx(0.5)


def test_summarize_with_a_perfect_model_beats_both_baselines():
    predictions = [
        {"date": date(2026, 1, i), "predicted_up": up, "actual_up": up, "actual_return": 0.01 if up else -0.01, "correct": True}
        for i, up in enumerate([True, False, True, False, True], start=1)
    ]

    result = _summarize("AAPL", predictions)

    assert result["hit_rate"] == pytest.approx(1.0)
    assert result["beats_always_up_baseline"] is True
    assert result["beats_random_baseline"] is True
    assert result["mean_daily_strategy_return"] > 0


def test_summarize_with_zero_costs_net_return_equals_gross_return():
    predictions = [
        {"date": date(2026, 1, i), "predicted_up": up, "actual_up": up, "actual_return": 0.01 if up else -0.01, "correct": True}
        for i, up in enumerate([True, False, True, False, True], start=1)
    ]

    result = _summarize("AAPL", predictions)

    assert result["fee_bps"] == 0.0
    assert result["slippage_bps"] == 0.0
    assert result["mean_daily_strategy_return_net_of_costs"] == pytest.approx(result["mean_daily_strategy_return"])
    assert result["num_trades"] == 5  # every day flips direction here


def test_summarize_only_charges_a_trade_when_position_actually_changes():
    # Same direction three days running, then a flip: 2 trades total (the
    # initial entry, and the one flip), not 4.
    predictions = [
        {"date": date(2026, 1, 1), "predicted_up": True, "actual_up": True, "actual_return": 0.01, "correct": True},
        {"date": date(2026, 1, 2), "predicted_up": True, "actual_up": True, "actual_return": 0.01, "correct": True},
        {"date": date(2026, 1, 3), "predicted_up": True, "actual_up": True, "actual_return": 0.01, "correct": True},
        {"date": date(2026, 1, 4), "predicted_up": False, "actual_up": False, "actual_return": -0.01, "correct": True},
    ]

    result = _summarize("AAPL", predictions, fee_bps=10.0, slippage_bps=5.0)

    assert result["num_trades"] == 2
    # cost_per_trade = (10+5)/10000 = 0.0015, charged on day 1 and day 4 only.
    expected_net = np.mean([0.01 - 0.0015, 0.01, 0.01, 0.01 - 0.0015])
    assert result["mean_daily_strategy_return_net_of_costs"] == pytest.approx(expected_net)
    assert result["mean_daily_strategy_return_net_of_costs"] < result["mean_daily_strategy_return"]


def test_empty_result_passes_through_fee_and_slippage_bps():
    result = _summarize("AAPL", [], fee_bps=3.0, slippage_bps=1.0)

    assert result["sample_size"] == 0
    assert result["fee_bps"] == 3.0
    assert result["slippage_bps"] == 1.0
    assert result["mean_daily_strategy_return_net_of_costs"] is None
    assert result["num_trades"] is None


def test_summarize_with_no_predictions_returns_empty_result():
    result = _summarize("AAPL", [])

    assert result["sample_size"] == 0
    assert result["reason"] is not None


def test_backtest_end_to_end_against_real_ingested_history_produces_a_well_formed_result(db_session):
    """Not asserting a specific accuracy number — that would be asserting a
    property of a random dataset, not of the code — just that a real,
    end-to-end walk-forward run against real ingested `PriceHistory` completes
    and returns a well-formed, internally consistent result."""
    rng = np.random.default_rng(99)
    prices = (100 * np.cumprod(1 + rng.normal(0.0002, 0.012, 70))).tolist()
    _ingest_prices(db_session, "AAPL", prices, date.today())

    result = backtest_ml_direction_signal(db_session, "AAPL")

    assert result["sample_size"] > 0
    assert 0.0 <= result["hit_rate"] <= 1.0
    assert 0.0 <= result["baseline_always_up_hit_rate"] <= 1.0
    assert result["date_range"]["start"] <= result["date_range"]["end"]
    assert result["beats_random_baseline"] == (result["hit_rate"] > 0.5)

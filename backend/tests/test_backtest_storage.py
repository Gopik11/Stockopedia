from app.backtesting.repository import BacktestRepository

SAMPLE_RESULT = {
    "sample_size": 100,
    "date_range": {"start": "2026-01-01", "end": "2026-04-10"},
    "hit_rate": 0.55,
    "precision": 0.56,
    "recall": 0.6,
    "baseline_always_up_hit_rate": 0.52,
    "baseline_random_hit_rate": 0.5,
    "beats_always_up_baseline": True,
    "beats_random_baseline": True,
    "mean_daily_strategy_return": 0.001,
    "mean_daily_buy_and_hold_return": 0.0005,
    "reason": None,
}


def test_upsert_creates_then_updates(db_session):
    repository = BacktestRepository(db_session)

    created = repository.upsert(symbol="AAPL", model_type="gradient_boosting", result=SAMPLE_RESULT)
    assert created.hit_rate == 0.55
    assert created.date_range_start.isoformat() == "2026-01-01"

    updated_result = {**SAMPLE_RESULT, "hit_rate": 0.61}
    updated = repository.upsert(symbol="AAPL", model_type="gradient_boosting", result=updated_result)

    assert updated.id == created.id
    assert updated.hit_rate == 0.61


def test_different_model_types_for_the_same_symbol_are_separate_rows(db_session):
    repository = BacktestRepository(db_session)

    repository.upsert(symbol="AAPL", model_type="gradient_boosting", result=SAMPLE_RESULT)
    repository.upsert(symbol="AAPL", model_type="random_forest", result={**SAMPLE_RESULT, "hit_rate": 0.48})

    rows = repository.get_for_symbol("AAPL")
    assert len(rows) == 2
    assert {r.model_type for r in rows} == {"gradient_boosting", "random_forest"}


def test_get_all_returns_every_symbol(db_session):
    repository = BacktestRepository(db_session)
    repository.upsert(symbol="AAPL", model_type="gradient_boosting", result=SAMPLE_RESULT)
    repository.upsert(symbol="MSFT", model_type="gradient_boosting", result=SAMPLE_RESULT)

    rows = repository.get_all()

    assert {r.symbol for r in rows} == {"AAPL", "MSFT"}


def test_upsert_handles_an_empty_result(db_session):
    empty_result = {
        "sample_size": 0, "date_range": None, "hit_rate": None, "precision": None, "recall": None,
        "baseline_always_up_hit_rate": None, "baseline_random_hit_rate": 0.5,
        "beats_always_up_baseline": None, "beats_random_baseline": None,
        "mean_daily_strategy_return": None, "mean_daily_buy_and_hold_return": None,
        "reason": "Not enough ingested prices.",
    }
    repository = BacktestRepository(db_session)

    record = repository.upsert(symbol="NOPE", model_type="gradient_boosting", result=empty_result)

    assert record.sample_size == 0
    assert record.date_range_start is None
    assert record.reason == "Not enough ingested prices."

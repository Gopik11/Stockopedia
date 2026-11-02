"""Regression tests for the 2026-11-02 outage: the daily intelligence
pipeline ran synchronously on the event loop at startup, on ~10 years of
history per symbol after the forecast backfill, and the API stopped
answering for 40+ minutes."""

import asyncio
import time

import pytest

from app.core.exceptions import ValidationAppError
from app.intelligence import scheduler as intelligence_scheduler
from app.market_data import portfolio_series


class _SlowPipeline:
    def __init__(self, db):
        pass

    def run(self):
        time.sleep(0.3)  # stands in for minutes of model fitting
        return []


class _FakeSession:
    def close(self):
        pass


@pytest.mark.asyncio
async def test_daily_pipeline_runs_off_the_event_loop(monkeypatch):
    monkeypatch.setattr(intelligence_scheduler, "DailyIntelligencePipeline", _SlowPipeline)
    monkeypatch.setattr(intelligence_scheduler, "SessionLocal", _FakeSession)

    ticks = 0

    async def heartbeat():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.02)
            ticks += 1

    beat = asyncio.create_task(heartbeat())
    await intelligence_scheduler.run_pipeline_once()
    beat.cancel()
    # The loop kept serving other coroutines while the pipeline worked.
    assert ticks >= 5


def test_one_symbol_failing_to_fit_does_not_drop_the_others(monkeypatch):
    from types import SimpleNamespace

    from app.intelligence import pipeline as pipeline_module

    position = lambda symbol: SimpleNamespace(instrument=SimpleNamespace(symbol=symbol), quantity=1, avg_cost=1)
    monkeypatch.setattr(pipeline_module.crud, "list_positions", lambda db, account_id: [position("BAD"), position("GOOD")])
    monkeypatch.setattr(
        pipeline_module,
        "build_portfolio_return_series",
        lambda db, positions: SimpleNamespace(
            symbols=["BAD", "GOOD"], prices_by_symbol={"BAD": [1.0], "GOOD": [1.0]},
            returns_by_symbol={}, factor_returns={}, weights={},
        ),
    )

    def fake_compute(symbol, *args):
        if symbol == "BAD":
            raise ValidationAppError("GARCH fitting failed to converge: ABNORMAL")
        return {}

    upserts = []
    pipeline = pipeline_module.DailyIntelligencePipeline.__new__(pipeline_module.DailyIntelligencePipeline)
    pipeline.db = None
    pipeline._compute_asset_signals = fake_compute
    pipeline.repository = SimpleNamespace(upsert=lambda **fields: upserts.append(fields["asset"]) or fields["asset"])

    account = SimpleNamespace(id=1, org_id="org", user_id="user")
    results = pipeline._run_for_account(account, None)
    assert results == ["GOOD"] and upserts == ["GOOD"]


def test_portfolio_series_reads_at_most_two_years(monkeypatch, db_session):
    from datetime import date, timedelta

    from app.db.models.position import Position
    from app.db.models.price_history import PriceHistory
    from app.portfolio.crud import get_or_create_instrument

    instrument = get_or_create_instrument(db_session, "LONG")
    start = date(2016, 1, 1)
    db_session.add_all(
        PriceHistory(instrument_id=instrument.id, price_date=start + timedelta(days=i), close_price=100.0 + i * 0.01)
        for i in range(2500)
    )
    db_session.commit()
    position = Position(account_id=1, instrument_id=instrument.id, quantity=10, avg_cost=100.0)
    position.instrument = instrument

    series = portfolio_series.build_portfolio_return_series(db_session, [position])
    assert len(series.prices_by_symbol["LONG"]) == portfolio_series.MAX_HISTORY_LENGTH
    assert series.dates_by_symbol["LONG"][-1] == (start + timedelta(days=2499)).isoformat()

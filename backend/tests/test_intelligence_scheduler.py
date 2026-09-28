import asyncio

import pytest

from app.core import metrics
from app.intelligence import scheduler


def _counter(job: str, outcome: str) -> float:
    return metrics.BACKGROUND_JOB_RUNS_TOTAL.labels(job=job, outcome=outcome)._value.get()


@pytest.mark.asyncio
async def test_run_daily_pipeline_forever_records_success_metric(monkeypatch):
    async def fake_once():
        return []

    monkeypatch.setattr(scheduler, "run_pipeline_once", fake_once)

    async def cancel_after_first_sleep(seconds):
        raise asyncio.CancelledError()

    monkeypatch.setattr(scheduler.asyncio, "sleep", cancel_after_first_sleep)

    before = _counter("intelligence", "success")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_daily_pipeline_forever()

    assert _counter("intelligence", "success") == before + 1


@pytest.mark.asyncio
async def test_run_daily_pipeline_forever_records_failure_metric(monkeypatch):
    async def failing_once():
        raise RuntimeError("boom")

    monkeypatch.setattr(scheduler, "run_pipeline_once", failing_once)

    async def cancel_after_first_sleep(seconds):
        raise asyncio.CancelledError()

    monkeypatch.setattr(scheduler.asyncio, "sleep", cancel_after_first_sleep)

    before = _counter("intelligence", "failure")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_daily_pipeline_forever()

    assert _counter("intelligence", "failure") == before + 1

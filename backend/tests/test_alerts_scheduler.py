import asyncio

import pytest

from app.alerts import scheduler
from app.core import metrics


def _counter(job: str, outcome: str) -> float:
    return metrics.BACKGROUND_JOB_RUNS_TOTAL.labels(job=job, outcome=outcome)._value.get()


@pytest.mark.asyncio
async def test_run_alert_notifications_forever_records_success_metric(monkeypatch):
    async def fake_once():
        return 0

    monkeypatch.setattr(scheduler, "run_alert_notifications_once", fake_once)

    async def cancel_after_first_sleep(seconds):
        raise asyncio.CancelledError()

    monkeypatch.setattr(scheduler.asyncio, "sleep", cancel_after_first_sleep)

    before = _counter("alerts", "success")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_alert_notifications_forever()

    assert _counter("alerts", "success") == before + 1


@pytest.mark.asyncio
async def test_run_alert_notifications_forever_records_failure_metric(monkeypatch):
    async def failing_once():
        raise RuntimeError("boom")

    monkeypatch.setattr(scheduler, "run_alert_notifications_once", failing_once)

    async def cancel_after_first_sleep(seconds):
        raise asyncio.CancelledError()

    monkeypatch.setattr(scheduler.asyncio, "sleep", cancel_after_first_sleep)

    before = _counter("alerts", "failure")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_alert_notifications_forever()

    assert _counter("alerts", "failure") == before + 1

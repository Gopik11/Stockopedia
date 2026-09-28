import asyncio

import pytest

from app.core import metrics
from app.reports import scheduler


def _counter(job: str, outcome: str) -> float:
    return metrics.BACKGROUND_JOB_RUNS_TOTAL.labels(job=job, outcome=outcome)._value.get()


def _sleep_once_then_cancel():
    """reports.scheduler calls asyncio.sleep twice per exercised path (the
    pre-run delay, then either the next loop's delay on success or the
    60s backoff on failure) — let the first call through, cancel on the
    second so exactly one real iteration completes before the test ends."""
    calls = {"n": 0}

    async def fake_sleep(seconds):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise asyncio.CancelledError()

    return fake_sleep


@pytest.mark.asyncio
async def test_run_weekly_report_scheduler_forever_records_success_metric(monkeypatch):
    async def fake_once():
        return 0

    monkeypatch.setattr(scheduler, "run_weekly_reports_once", fake_once)
    monkeypatch.setattr(scheduler.asyncio, "sleep", _sleep_once_then_cancel())

    before = _counter("reports", "success")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_weekly_report_scheduler_forever()

    assert _counter("reports", "success") == before + 1


@pytest.mark.asyncio
async def test_run_weekly_report_scheduler_forever_records_failure_metric(monkeypatch):
    async def failing_once():
        raise RuntimeError("boom")

    monkeypatch.setattr(scheduler, "run_weekly_reports_once", failing_once)
    monkeypatch.setattr(scheduler.asyncio, "sleep", _sleep_once_then_cancel())

    before = _counter("reports", "failure")
    with pytest.raises(asyncio.CancelledError):
        await scheduler.run_weekly_report_scheduler_forever()

    assert _counter("reports", "failure") == before + 1

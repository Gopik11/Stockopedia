import asyncio

import pytest

from app.broker import background
from app.core import metrics
from tests.conftest import TestingSessionLocal

CREDENTIALS = {"api_key": "key", "api_secret": "secret", "base_url": "https://paper-api.alpaca.markets"}


class _FakeSyncResult:
    def __init__(self, errors=None):
        self.errors = errors or []


def _counter(job: str, outcome: str) -> float:
    return metrics.BACKGROUND_JOB_RUNS_TOTAL.labels(job=job, outcome=outcome)._value.get()


def _sleep_once_then_cancel():
    """run_periodic_sync sleeps at the *top* of each loop iteration, so the
    first call must succeed (letting the sync work underneath it run) and the
    second call (top of the next iteration) cancels the loop."""
    calls = {"n": 0}

    async def fake_sleep(seconds):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise asyncio.CancelledError()

    return fake_sleep


@pytest.mark.asyncio
async def test_run_periodic_sync_records_success_metric_per_credential(client, monkeypatch):
    # run_periodic_sync opens its own SessionLocal() (the production session
    # factory) rather than taking a session via dependency injection, since it
    # also runs from a background asyncio task with no request to inject one
    # — same fix test_report_scheduler.py already needed for the same reason.
    monkeypatch.setattr(background, "SessionLocal", TestingSessionLocal)
    account_id = client.post("/portfolio/accounts", json={"name": "Metrics Sync"}).json()["id"]
    client.post("/broker/connect", json={"account_id": account_id, "credentials": CREDENTIALS})

    monkeypatch.setattr(background.service, "sync_positions", lambda db, org_id, account_id: _FakeSyncResult())
    monkeypatch.setattr(background.service, "sync_trades", lambda db, org_id, account_id: _FakeSyncResult())
    monkeypatch.setattr(background.asyncio, "sleep", _sleep_once_then_cancel())

    before = _counter("broker_sync", "success")
    with pytest.raises(asyncio.CancelledError):
        await background.run_periodic_sync(interval_seconds=0.01)

    assert _counter("broker_sync", "success") == before + 1


@pytest.mark.asyncio
async def test_run_periodic_sync_records_failure_metric_per_credential(client, monkeypatch):
    monkeypatch.setattr(background, "SessionLocal", TestingSessionLocal)
    account_id = client.post("/portfolio/accounts", json={"name": "Metrics Sync Fail"}).json()["id"]
    client.post("/broker/connect", json={"account_id": account_id, "credentials": CREDENTIALS})

    def raising_sync(db, org_id, account_id):
        raise RuntimeError("boom")

    monkeypatch.setattr(background.service, "sync_positions", raising_sync)
    monkeypatch.setattr(background.asyncio, "sleep", _sleep_once_then_cancel())

    before = _counter("broker_sync", "failure")
    with pytest.raises(asyncio.CancelledError):
        await background.run_periodic_sync(interval_seconds=0.01)

    assert _counter("broker_sync", "failure") == before + 1

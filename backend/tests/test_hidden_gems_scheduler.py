import asyncio
from datetime import datetime, timezone

import fakeredis
import pytest

from app.hidden_gems import scheduler
from app.jobs.run_lock import RunLock
from app.stock_signals import pipeline as stock_signals_pipeline


@pytest.fixture
def lock_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    return client


class _FakeSession:
    def close(self):
        pass


def test_next_run_is_the_coming_saturday_slot():
    wednesday = datetime(2026, 9, 30, 3, 0, tzinfo=timezone.utc)
    assert scheduler.seconds_until_next_run(wednesday, 5, 14) == (3 * 24 + 11) * 3600
    saturday_before = datetime(2026, 10, 3, 13, 0, tzinfo=timezone.utc)
    assert scheduler.seconds_until_next_run(saturday_before, 5, 14) == 3600
    saturday_after = datetime(2026, 10, 3, 14, 0, tzinfo=timezone.utc)
    assert scheduler.seconds_until_next_run(saturday_after, 5, 14) == 7 * 24 * 3600


def test_run_job_takes_and_releases_its_own_lock(lock_redis, monkeypatch):
    seen = []

    class FakePipeline:
        def __init__(self, db):
            pass

        def run(self, limit=None, finalists=None):
            seen.append((scheduler.run_in_progress(), limit, finalists))
            return 42

    monkeypatch.setattr(scheduler, "SessionLocal", _FakeSession)
    monkeypatch.setattr(scheduler, "HiddenGemsPipeline", FakePipeline)

    assert scheduler.run_job(limit=60, finalists=20, heartbeat_seconds=0.01) == 42
    assert seen == [(True, 60, 20)]
    assert scheduler.run_in_progress() is False


def test_run_job_does_not_start_while_stock_signals_is_running(lock_redis, monkeypatch):
    monkeypatch.setattr(scheduler, "HiddenGemsPipeline", lambda db: pytest.fail("pipeline must not run"))
    stock_signals_pipeline.acquire_run_lock()

    assert scheduler.run_job() is None
    assert scheduler.run_in_progress() is False


def test_run_job_skips_when_another_scan_holds_the_lock(lock_redis, monkeypatch):
    monkeypatch.setattr(scheduler, "HiddenGemsPipeline", lambda db: pytest.fail("pipeline must not run"))
    RunLock("hidden_gems:run_lock").acquire()
    assert scheduler.run_job() is None


def test_scheduler_never_runs_at_startup(monkeypatch):
    started = []
    monkeypatch.setattr(scheduler, "run_job", lambda *args, **kwargs: started.append(True))

    async def main():
        task = asyncio.create_task(scheduler.run_hidden_gems_forever())
        await asyncio.sleep(0.05)
        task.cancel()

    asyncio.run(main())
    assert started == []

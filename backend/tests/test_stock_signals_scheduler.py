import time
from datetime import datetime, timezone

import fakeredis
import pytest

from app.stock_signals import pipeline, scheduler
from app.stock_signals.scheduler import run_job, seconds_until_next_run


def _utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def test_later_the_same_weekday():
    # Tuesday 10:00 -> Tuesday 22:00
    assert seconds_until_next_run(_utc(2026, 9, 29, 10, 0), 22) == 12 * 3600


def test_after_the_run_hour_rolls_to_the_next_day():
    # Tuesday 23:00 -> Wednesday 22:00
    assert seconds_until_next_run(_utc(2026, 9, 29, 23, 0), 22) == 23 * 3600


def test_friday_night_skips_the_weekend():
    # Friday 23:00 -> Monday 22:00
    assert seconds_until_next_run(_utc(2026, 10, 2, 23, 0), 22) == (2 * 24 + 23) * 3600


def test_never_zero_so_startup_does_not_trigger_a_run():
    # Exactly at the run hour -> the next weekday's slot, not "now".
    assert seconds_until_next_run(_utc(2026, 9, 29, 22, 0), 22) == 24 * 3600


class _FakeSession:
    def close(self) -> None:
        pass


@pytest.fixture
def lock_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    monkeypatch.setattr(scheduler, "SessionLocal", _FakeSession)
    return client


def _fake_pipeline(monkeypatch, body):
    class FakePipeline:
        def __init__(self, db) -> None:
            pass

        def run(self, limit=None) -> int:
            return body()

    monkeypatch.setattr(scheduler, "StockSignalPipeline", FakePipeline)


def test_a_stale_lock_from_a_dead_process_does_not_skip_the_run(lock_redis, monkeypatch):
    # A container recreated mid-run leaves its lock behind, but stops heartbeating.
    pipeline.acquire_run_lock()
    lock_redis.pexpire(pipeline.RUN_LOCK_KEY, 20)
    time.sleep(0.05)
    _fake_pipeline(monkeypatch, lambda: 7)

    assert run_job() == 7
    assert pipeline.run_in_progress() is False


def test_a_live_lock_still_skips_the_run(lock_redis, monkeypatch):
    live_owner = pipeline.acquire_run_lock()
    calls: list[int] = []
    _fake_pipeline(monkeypatch, lambda: calls.append(1) or 1)

    assert run_job() is None
    assert calls == []
    assert lock_redis.get(pipeline.RUN_LOCK_KEY) == live_owner


def test_the_heartbeat_keeps_a_long_run_locked(lock_redis, monkeypatch):
    seen: list[bool] = []

    def slow_run() -> int:
        # Shorter than a heartbeat can survive only if something refreshes it.
        lock_redis.pexpire(pipeline.RUN_LOCK_KEY, 150)
        time.sleep(0.4)
        seen.append(pipeline.run_in_progress())
        seen.append(lock_redis.ttl(pipeline.RUN_LOCK_KEY) > 1)
        return 3

    _fake_pipeline(monkeypatch, slow_run)

    assert run_job(heartbeat_seconds=0.05) == 3
    assert seen == [True, True]
    assert pipeline.run_in_progress() is False


def test_a_failed_run_releases_its_lock(lock_redis, monkeypatch):
    def boom() -> int:
        raise RuntimeError("upstream exploded")

    _fake_pipeline(monkeypatch, boom)

    with pytest.raises(RuntimeError):
        run_job()
    assert pipeline.run_in_progress() is False


def test_finishing_does_not_release_a_lock_another_run_took_over(lock_redis, monkeypatch):
    def lose_the_lock() -> int:
        lock_redis.set(pipeline.RUN_LOCK_KEY, "other-process:token", ex=pipeline.RUN_LOCK_TTL_SECONDS)
        return 1

    _fake_pipeline(monkeypatch, lose_the_lock)

    assert run_job(heartbeat_seconds=0.05) == 1
    assert lock_redis.get(pipeline.RUN_LOCK_KEY) == "other-process:token"

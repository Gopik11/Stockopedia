import threading

import fakeredis
import pytest

from app.jobs.run_lock import RunLock, heartbeating


@pytest.fixture
def lock_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    return client


def test_locks_with_different_keys_are_independent(lock_redis):
    first, second = RunLock("job:a"), RunLock("job:b")
    token_a = first.acquire()
    assert token_a and second.acquire()
    assert first.acquire() is None
    assert first.release(token_a) is True
    assert first.in_progress() is False and second.in_progress() is True


def test_release_and_refresh_only_by_the_owner(lock_redis):
    lock = RunLock("job:a", ttl_seconds=60)
    token = lock.acquire()
    lock_redis.expire("job:a", 5)
    assert lock.refresh("someone-else") is False
    assert lock.release("someone-else") is False
    assert lock.refresh(token) is True
    assert lock_redis.ttl("job:a") > 5


def test_heartbeating_keeps_the_lock_alive_until_the_block_exits(lock_redis):
    lock = RunLock("job:a", ttl_seconds=60)
    token = lock.acquire()
    lock_redis.expire("job:a", 1)
    refreshed = threading.Event()

    def refresh(value):
        result = lock.refresh(value)
        refreshed.set()
        return result

    with heartbeating(refresh, token, 0.01, "Test job"):
        assert refreshed.wait(1.0)
    assert lock_redis.ttl("job:a") > 1

"""A heartbeated Redis run lock, one per job key.

The lock is heartbeated rather than held for the length of a run: the owner
refreshes it every `heartbeat_seconds`, so a lock left behind by a process that
died mid-run (e.g. the backend container recreated by a deploy while Redis
persists) expires within `ttl_seconds` instead of blocking manual and
scheduled runs for hours.

Redis is always reached through `cache.redis_client` at call time (a module
attribute), so tests can swap in fakeredis.
"""

import logging
import os
import socket
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import redis

from app.market_data import cache

logger = logging.getLogger(__name__)

DEFAULT_TTL_SECONDS = 120
DEFAULT_HEARTBEAT_SECONDS = 30
# Identifies this process in the lock value, for debugging who holds it.
PROCESS_ID = f"{socket.gethostname()}:{os.getpid()}:{int(time.time())}"


class RunLock:
    def __init__(self, key: str, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> None:
        self.key = key
        self.ttl_seconds = ttl_seconds

    def new_token(self) -> str:
        return f"{PROCESS_ID}:{uuid.uuid4().hex}"

    def try_set(self, token: str) -> bool:
        return bool(cache.redis_client.set(self.key, token, nx=True, ex=self.ttl_seconds))

    def acquire(self) -> str | None:
        """Returns the owner token if the lock was taken, None if another run holds it."""
        token = self.new_token()
        return token if self.try_set(token) else None

    def _if_owner(self, token: str, action: Callable[[redis.client.Pipeline], object]) -> bool:
        """Applies `action` to the lock only if it still holds `token`, atomically
        (WATCH/MULTI compare-and-set, so it works without server-side Lua)."""
        with cache.redis_client.pipeline() as pipe:
            try:
                pipe.watch(self.key)
                if pipe.get(self.key) != token:
                    pipe.unwatch()
                    return False
                pipe.multi()
                action(pipe)
                pipe.execute()
                return True
            except redis.WatchError:
                return False

    def refresh(self, token: str) -> bool:
        """Extends the lock's TTL; False means it expired or now belongs to someone else."""
        return self._if_owner(token, lambda pipe: pipe.expire(self.key, self.ttl_seconds))

    def release(self, token: str) -> bool:
        """Deletes the lock only if this owner still holds it."""
        return self._if_owner(token, lambda pipe: pipe.delete(self.key))

    def in_progress(self) -> bool:
        return bool(cache.redis_client.exists(self.key))


def heartbeat(refresh: Callable[[str], bool], token: str, stop: threading.Event, interval: float, label: str) -> None:
    """Keeps a run lock alive while this process is working. If the process
    dies, the heartbeat dies with it and the lock expires on its own."""
    while not stop.wait(interval):
        try:
            if not refresh(token):
                logger.warning("%s: run lock was lost mid-run (expired or taken over)", label)
                return
        except Exception:
            logger.exception("%s: run lock heartbeat failed; retrying", label)


@contextmanager
def heartbeating(refresh: Callable[[str], bool], token: str, interval: float, label: str) -> Iterator[None]:
    """Runs `heartbeat` in a daemon thread for the duration of the block."""
    stop = threading.Event()
    thread = threading.Thread(
        target=heartbeat, args=(refresh, token, stop, interval, label), name=f"{label}-lock-heartbeat", daemon=True
    )
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()

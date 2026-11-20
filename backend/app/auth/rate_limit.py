"""Sign-in brute-force protection, kept in Redis.

Failed sign-ins are counted per email and per client IP over a sliding
15-minute window: 5 failures for one email, or 30 from one IP, block further
attempts until the window passes (HTTP 429 with retry_after_seconds). A
successful sign-in clears that email's count. If Redis is unreachable the
limiter fails open — sign-in keeps working, with a warning logged — rather
than locking every user out.
"""

import hashlib
import logging

from app.core.exceptions import TooManyRequestsError
from app.market_data import cache

logger = logging.getLogger(__name__)

WINDOW_SECONDS = 15 * 60
MAX_FAILURES_PER_EMAIL = 5
MAX_FAILURES_PER_IP = 30


def _keys(email: str, ip: str | None) -> list[tuple[str, int]]:
    email_key = "auth:fail:email:" + hashlib.sha256(email.strip().lower().encode()).hexdigest()
    keys = [(email_key, MAX_FAILURES_PER_EMAIL)]
    if ip:
        keys.append(("auth:fail:ip:" + ip, MAX_FAILURES_PER_IP))
    return keys


def check_allowed(email: str, ip: str | None) -> None:
    try:
        for key, limit in _keys(email, ip):
            count = int(cache.redis_client.get(key) or 0)
            if count >= limit:
                retry = max(int(cache.redis_client.ttl(key)), 1)
                raise TooManyRequestsError(
                    f"Too many failed sign-in attempts — try again in about {max(retry // 60, 1)} minute(s)",
                    extra={"retry_after_seconds": retry},
                )
    except TooManyRequestsError:
        raise
    except Exception as exc:  # noqa: BLE001 - never block sign-in on a Redis outage
        logger.warning("Sign-in rate limiter unavailable, allowing attempt: %s", exc)


def record_failure(email: str, ip: str | None) -> None:
    try:
        for key, _limit in _keys(email, ip):
            count = cache.redis_client.incr(key)
            if count == 1:
                cache.redis_client.expire(key, WINDOW_SECONDS)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Sign-in rate limiter unavailable, failure not counted: %s", exc)


def record_success(email: str) -> None:
    try:
        cache.redis_client.delete(_keys(email, None)[0][0])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Sign-in rate limiter unavailable: %s", exc)

import json
from typing import Any

import redis

from app.core.config import settings

# protocol=2 (RESP2) for Redis < 6 / Windows Redis 3.x which lack HELLO/RESP3
redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, protocol=2)


def cache_get(key: str) -> Any | None:
    raw = redis_client.get(key)
    if raw is None:
        return None
    return json.loads(raw)


def cache_set(key: str, value: Any, ttl_seconds: int | None = None) -> None:
    ttl = ttl_seconds if ttl_seconds is not None else settings.CACHE_TTL_SECONDS
    redis_client.set(key, json.dumps(value), ex=ttl)

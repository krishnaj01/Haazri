"""Redis helpers. Redis is never authoritative: failures surface as 503 (fail closed)."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from common.errors import ServiceUnavailable

_RELEASE_LOCK = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
end
return 0
"""


def create_redis(url: str) -> "Redis":
    return Redis.from_url(url, decode_responses=True)


def get_redis(request: Request) -> "Redis":
    client: Redis = request.app.state.redis
    return client


@asynccontextmanager
async def redis_guard() -> AsyncIterator[None]:
    """Translate Redis connectivity errors into a 503 so challenge-sensitive ops fail closed."""
    try:
        yield
    except RedisError as exc:
        raise ServiceUnavailable(
            "Cache is unavailable, please retry", code="cache_unavailable"
        ) from exc


@asynccontextmanager
async def redis_lock(redis: "Redis", key: str, ttl_ms: int) -> AsyncIterator[bool]:
    """Best-effort distributed lock. Yields True if acquired; releases only our own token."""
    token = uuid.uuid4().hex
    acquired = bool(await redis.set(key, token, nx=True, px=ttl_ms))
    try:
        yield acquired
    finally:
        if acquired:
            await redis.eval(_RELEASE_LOCK, 1, key, token)  # type: ignore[misc]

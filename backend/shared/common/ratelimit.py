"""Sliding-window-counter rate limiter backed by Redis (atomic via Lua)."""

from dataclasses import dataclass

from redis.asyncio import Redis

# Weighted sliding window: count = prev_window * overlap + current_window.
_SLIDING_WINDOW = """
local cur_key = KEYS[1]
local prev_key = KEYS[2]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local elapsed = tonumber(ARGV[3])
local cur = tonumber(redis.call('get', cur_key) or '0')
local prev = tonumber(redis.call('get', prev_key) or '0')
local weighted = prev * ((window - elapsed) / window) + cur
if weighted >= limit then
  return {0, math.floor(weighted)}
end
cur = redis.call('incr', cur_key)
if cur == 1 then redis.call('expire', cur_key, window * 2) end
return {1, math.floor(weighted) + 1}
"""


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_after: int


class RateLimiter:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        self._script = redis.register_script(_SLIDING_WINDOW)

    async def hit(
        self, key: str, *, limit: int, window_seconds: int, now: float
    ) -> RateLimitResult:
        bucket = int(now // window_seconds)
        elapsed = now - bucket * window_seconds
        allowed, count = await self._script(
            keys=[f"rl:{key}:{bucket}", f"rl:{key}:{bucket - 1}"],
            args=[limit, window_seconds, elapsed],
        )
        return RateLimitResult(
            allowed=bool(allowed),
            limit=limit,
            remaining=max(0, limit - int(count)),
            reset_after=max(1, int(window_seconds - elapsed)),
        )

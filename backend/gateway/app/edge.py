"""Edge checks that run before a request is proxied: JWT authentication + rate limiting."""

import time

from fastapi import Request
from redis.exceptions import RedisError

from app.routing import Route, RouteTable
from common.context import client_ip_ctx
from common.errors import RateLimited, Unauthorized
from common.logging import get_logger
from common.ratelimit import RateLimiter
from common.security.jwt import JWTVerifier

log = get_logger(__name__)


async def authenticate(request: Request, route: Route, verifier: JWTVerifier) -> str | None:
    """Return the caller's user id (if any). Required routes reject missing/invalid tokens."""
    header = request.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else None
    if route.auth == "required":
        if not token:
            raise Unauthorized("Missing bearer token", code="missing_token")
        return str((await verifier.verify(token)).sub)
    return None


async def rate_limit(
    limiter: RateLimiter | None, table: RouteTable, route: Route, user_id: str | None
) -> dict[str, str]:
    """Sliding-window limit per (tier, user-or-ip). Fails open if Redis is unreachable."""
    if limiter is None:
        return {}
    tier = table.tiers[route.tier]
    identity = f"u:{user_id}" if user_id else f"ip:{client_ip_ctx.get() or 'unknown'}"
    try:
        result = await limiter.hit(
            f"{route.tier}:{identity}",
            limit=tier.limit,
            window_seconds=tier.window,
            now=time.time(),
        )
    except RedisError as exc:
        log.warning("rate_limiter_unavailable", error=str(exc))
        return {}
    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
        "X-RateLimit-Reset": str(result.reset_after),
    }
    if not result.allowed:
        raise RateLimited(
            "Too many requests, slow down",
            details={"retry_after": result.reset_after, "headers": headers},
        )
    return headers

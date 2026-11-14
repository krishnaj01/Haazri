import fakeredis
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from redis.exceptions import ConnectionError as RedisConnectionError

from common.config import BaseServiceSettings
from common.errors import Conflict, ServiceUnavailable, register_exception_handlers
from common.logging import RequestContextMiddleware
from common.ratelimit import RateLimiter
from common.redis import redis_guard, redis_lock
from common.security.rbac import (
    PROFESSOR_ONLY,
    ROLE_PERMISSIONS,
    STUDENT_ONLY,
    Permission,
    Role,
    permissions_for,
)


@pytest.fixture
def redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


async def test_sliding_window(redis) -> None:
    rl = RateLimiter(redis)
    results = [await rl.hit("k", limit=3, window_seconds=10, now=100.0 + i) for i in range(4)]
    assert [r.allowed for r in results] == [True, True, True, False]
    assert results[2].remaining == 0
    # Halfway through the next window, half of the previous window's weight remains.
    assert (await rl.hit("k", limit=3, window_seconds=10, now=115.0)).allowed is True


async def test_lock_is_exclusive_and_owned(redis) -> None:
    async with redis_lock(redis, "lock", ttl_ms=5000) as first:
        async with redis_lock(redis, "lock", ttl_ms=5000) as second:
            assert first is True and second is False
        assert await redis.get("lock") is not None  # the loser didn't release it
    assert await redis.get("lock") is None


async def test_redis_guard_translates_errors() -> None:
    with pytest.raises(ServiceUnavailable):
        async with redis_guard():
            raise RedisConnectionError("down")


def test_role_permissions() -> None:
    assert permissions_for(None) == frozenset()
    assert not (ROLE_PERMISSIONS[Role.ADMIN] & STUDENT_ONLY)
    assert Permission.DEVICE_REVOKE in ROLE_PERMISSIONS[Role.PROFESSOR]
    assert Permission.COURSE_MANAGE not in ROLE_PERMISSIONS[Role.PROFESSOR]
    assert Permission.ATTENDANCE_MARK in ROLE_PERMISSIONS[Role.STUDENT]
    # Manual attendance is the teaching professor's call; admins don't get it.
    assert Permission.ATTENDANCE_MARK_MANUAL in ROLE_PERMISSIONS[Role.PROFESSOR]
    assert not (ROLE_PERMISSIONS[Role.ADMIN] & PROFESSOR_ONLY)
    assert Permission.ATTENDANCE_MARK_MANUAL not in ROLE_PERMISSIONS[Role.STUDENT]


def test_comma_lists_from_env(monkeypatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "https://a.test, https://b.test")
    monkeypatch.setenv("TRUSTED_PROXIES", '["10.0.0.0/8"]')
    s = BaseServiceSettings()
    assert s.cors_origins == ["https://a.test", "https://b.test"]
    assert s.trusted_proxies == ["10.0.0.0/8"]


def test_error_envelopes() -> None:
    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    class Body(BaseModel):
        n: int

    @app.post("/v")
    async def v(body: Body) -> dict[str, int]:
        return {"n": body.n}

    @app.get("/conflict")
    async def conflict() -> None:
        raise Conflict("nope", code="custom")

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret detail")

    c = TestClient(app, raise_server_exceptions=False)
    r = c.post("/v", json={"n": "x"}, headers={"X-Request-ID": "abc"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert r.json()["error"]["request_id"] == "abc" and r.headers["x-request-id"] == "abc"
    err = c.get("/conflict").json()["error"]
    assert (err["code"], err["message"], err["details"]) == ("custom", "nope", None) and err[
        "request_id"
    ]
    assert c.get("/missing").json()["error"]["code"] == "not_found"
    crashed = c.get("/boom")
    assert crashed.status_code == 500 and "secret" not in crashed.text

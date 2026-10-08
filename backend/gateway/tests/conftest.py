import json
from collections.abc import AsyncIterator
from typing import Any

import fakeredis
import httpx
import pytest
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.config import Settings
from app.main import create_app
from common.ratelimit import RateLimiter
from common.security.rbac import Role
from common.testing.keys import bearer, make_token, make_verifier


def echo_app(name: str) -> FastAPI:
    """Stands in for an upstream service: reflects what the gateway forwarded."""
    upstream = FastAPI(openapi_url=None)

    @upstream.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @upstream.get("/openapi.json")
    async def openapi() -> dict[str, Any]:
        return {
            "paths": {
                f"/api/v1/{name}/thing": {"get": {"summary": name}},
                "/internal/x": {"get": {}},
                "/health": {"get": {}},
            },
            "components": {"schemas": {f"{name.title()}Model": {"type": "object"}}},
        }

    @upstream.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def echo(request: Request, path: str) -> Response:
        if path.endswith("set-cookies"):
            resp = JSONResponse({"ok": True})
            resp.set_cookie("a", "1")
            resp.set_cookie("b", "2")
            return resp
        if path.endswith("teapot"):
            return JSONResponse(
                {"error": {"code": "teapot", "message": "short and stout"}}, status_code=418
            )
        return JSONResponse(
            {
                "service": name,
                "method": request.method,
                "path": request.url.path,
                "query": list(request.query_params.multi_items()),
                "headers": dict(request.headers),
                "body": (await request.body()).decode(),
            }
        )

    return upstream


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", cors_origins=["https://app.test"])


@pytest.fixture
def redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def upstreams() -> dict[str, httpx.AsyncClient]:
    return {
        name: httpx.AsyncClient(
            transport=httpx.ASGITransport(app=echo_app(name)), base_url=f"http://{name}"
        )
        for name in ("auth", "session", "attendance", "academic")
    }


@pytest.fixture
def app(settings, redis, upstreams):  # type: ignore[no-untyped-def]
    application = create_app(settings)
    application.state.redis = redis
    application.state.upstreams = upstreams
    application.state.jwt_verifier = make_verifier()
    application.state.limiter = RateLimiter(redis)
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:  # type: ignore[no-untyped-def]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://gw.test"
    ) as c:
        yield c


@pytest.fixture
def token() -> dict[str, str]:
    return bearer(make_token(role=Role.STUDENT))


def echoed(resp: httpx.Response) -> dict[str, Any]:
    assert resp.status_code == 200, resp.text
    return json.loads(resp.text)

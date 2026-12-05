"""Public API gateway: the only HTTP entry point to the platform."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.config import Settings, get_settings
from app.docs import merged_openapi
from app.edge import authenticate, rate_limit
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.proxy import proxy_http
from app.public_config import PublicConfig, public_config
from app.routing import RouteTable
from app.ws_proxy import relay, to_ws_url
from common.app_factory import build_verifier
from common.errors import (
    AppError,
    NotFound,
    RateLimited,
    error_response,
    register_exception_handlers,
)
from common.logging import RequestContextMiddleware, configure_logging, get_logger
from common.ratelimit import RateLimiter
from common.redis import create_redis

log = get_logger(__name__)
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    table = RouteTable.load(settings.routes_file, set(settings.upstreams))
    client_config = public_config(institution=settings.institution)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_json)
        owned_clients = not hasattr(app.state, "upstreams")
        if owned_clients:
            limits = httpx.Limits(max_connections=200, max_keepalive_connections=50)
            app.state.upstreams = {
                name: httpx.AsyncClient(
                    base_url=url, timeout=settings.upstream_timeout_seconds, limits=limits
                )
                for name, url in settings.upstreams.items()
            }
        owned_redis = not hasattr(app.state, "redis")
        if owned_redis:
            app.state.redis = create_redis(settings.redis_url)
        if not hasattr(app.state, "jwt_verifier"):
            app.state.jwt_verifier = build_verifier(settings)
        if not hasattr(app.state, "limiter"):
            app.state.limiter = (
                RateLimiter(app.state.redis) if settings.rate_limit_enabled else None
            )
        yield
        if owned_clients:
            await asyncio.gather(*(c.aclose() for c in app.state.upstreams.values()))
        if owned_redis:
            await app.state.redis.aclose()

    app = FastAPI(
        title="Haazri API Gateway",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.routes = table
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.hsts)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=METHODS,
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=[
            "X-Request-ID",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "Retry-After",
            "Content-Disposition",
        ],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware, trusted_proxies=settings.trusted_proxies)
    register_exception_handlers(app)

    @app.exception_handler(RateLimited)
    async def _rate_limited(_: Request, exc: RateLimited) -> JSONResponse:
        headers = dict(exc.details["headers"]) | {"Retry-After": str(exc.details["retry_after"])}
        return error_response(
            429, exc.code, exc.message, {"retry_after": exc.details["retry_after"]}, headers
        )

    @app.get("/health", include_in_schema=False)
    async def health() -> JSONResponse:
        async def check(name: str, client: httpx.AsyncClient) -> tuple[str, str]:
            try:
                resp = await client.get("/health", timeout=3)
                return name, resp.json().get(
                    "status", "down"
                ) if resp.status_code == 200 else "down"
            except (httpx.HTTPError, ValueError):
                return name, "down"

        results = dict(await asyncio.gather(*(check(n, c) for n, c in app.state.upstreams.items())))
        try:
            await app.state.redis.ping()
            results["redis"] = "ok"
        except Exception:
            results["redis"] = "down"
        healthy = all(v == "ok" for v in results.values())
        return JSONResponse(
            {"status": "ok" if healthy else "degraded", "service": "gateway", "checks": results},
            status_code=200 if healthy else 503,
        )

    @app.get("/openapi.json", include_in_schema=False)
    async def openapi() -> dict[str, Any]:
        return await merged_openapi(app.state.upstreams)

    @app.get("/docs", include_in_schema=False)
    async def docs() -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url="/openapi.json",
            title="Haazri API",
            swagger_ui_parameters={"persistAuthorization": True},
        )

    @app.get("/api/v1/config", response_model=PublicConfig, tags=["config"])
    async def config(response: Response) -> PublicConfig:
        """Tunables the web client shows (threshold, streak alert, window lengths). No auth."""
        response.headers["Cache-Control"] = "public, max-age=300"
        return client_config

    @app.api_route("/api/{path:path}", methods=METHODS, include_in_schema=False)
    async def gateway(request: Request) -> Response:
        route = table.resolve(request.url.path)
        if route is None:
            raise NotFound("No such endpoint", code="route_not_found")
        user_id = await authenticate(request, route, app.state.jwt_verifier)
        limit_headers = await rate_limit(app.state.limiter, table, route, user_id)
        response = await proxy_http(request, route, app.state.upstreams[route.upstream])
        response.headers.update(limit_headers)
        return response

    @app.websocket("/api/{path:path}")
    async def gateway_ws(websocket: WebSocket) -> None:
        route = table.resolve(websocket.url.path, websocket=True)
        if route is None:
            await websocket.close(code=4404)
            return
        try:
            await rate_limit(app.state.limiter, table, route, None)
        except AppError:
            await websocket.close(code=4429)
            return
        base = settings.upstreams[route.upstream]
        await relay(websocket, to_ws_url(base, websocket.url.path, websocket.url.query))

    return app


app = create_app()

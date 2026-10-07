"""Builds a FastAPI app with the cross-cutting pieces every service shares.

Resources (db, redis, jwt verifier, http clients) are created in the lifespan only when
they are not already present on `app.state` — tests pre-populate them to inject fakes.
"""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from common.config import BaseServiceSettings
from common.db import Database
from common.errors import register_exception_handlers
from common.logging import RequestContextMiddleware, configure_logging, get_logger
from common.redis import create_redis
from common.security.jwt import JWTVerifier

LifespanHook = Callable[[FastAPI], AbstractAsyncContextManager[None]]
log = get_logger(__name__)


def build_verifier(settings: BaseServiceSettings) -> JWTVerifier:
    return JWTVerifier(
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        public_key_pem=settings.jwt_public_key,
        jwks_url=None if settings.jwt_public_key else settings.jwks_url,
        cache_seconds=settings.jwks_cache_seconds,
    )


def create_service_app(
    settings: BaseServiceSettings,
    *,
    title: str,
    routers: list[APIRouter],
    extra_lifespan: LifespanHook | None = None,
    use_db: bool = True,
    cors: bool = False,
    **fastapi_kwargs: Any,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_json)
        owned: list[str] = []
        if use_db and not hasattr(app.state, "db"):
            app.state.db = Database(
                settings.database_url,
                pool_size=settings.db_pool_size,
                max_overflow=settings.db_max_overflow,
            )
            owned.append("db")
        if not hasattr(app.state, "redis"):
            app.state.redis = create_redis(settings.redis_url)
            owned.append("redis")
        if not hasattr(app.state, "jwt_verifier"):
            app.state.jwt_verifier = build_verifier(settings)
        log.info("service_started", service=settings.service_name)
        try:
            if extra_lifespan:
                async with extra_lifespan(app):
                    yield
            else:
                yield
        finally:
            if "redis" in owned:
                await app.state.redis.aclose()
            if "db" in owned:
                await app.state.db.dispose()

    app = FastAPI(title=title, lifespan=lifespan, **fastapi_kwargs)
    app.state.settings = settings
    app.add_middleware(RequestContextMiddleware)
    if cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    register_exception_handlers(app)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, Any]:
        checks: dict[str, str] = {}
        if use_db:
            try:
                async with app.state.db.engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                checks["db"] = "ok"
            except Exception:  # noqa: BLE001 - health must never raise
                checks["db"] = "down"
        try:
            await app.state.redis.ping()
            checks["redis"] = "ok"
        except Exception:  # noqa: BLE001
            checks["redis"] = "down"
        status = "ok" if all(v == "ok" for v in checks.values()) else "degraded"
        return {"status": status, "service": settings.service_name, "checks": checks}

    for router in routers:
        app.include_router(router)
    return app

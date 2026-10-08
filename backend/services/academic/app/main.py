from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import routers
from app.core.config import Settings, get_settings
from app.services.clients import AuthClient, SessionClient
from common.app_factory import create_service_app
from common.internal import InternalClient


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        token = settings.internal_token.get_secret_value()
        owned: list[InternalClient] = []
        if not hasattr(app.state, "auth_client"):
            client = InternalClient(settings.auth_service_url, token, timeout=30.0)
            owned.append(client)
            app.state.auth_client = AuthClient(client)
        if not hasattr(app.state, "session_client"):
            client = InternalClient(settings.session_service_url, token)
            owned.append(client)
            app.state.session_client = SessionClient(client)
        try:
            yield
        finally:
            for c in owned:
                await c.aclose()

    return create_service_app(
        settings,
        title="Academic Service",
        routers=routers,
        extra_lifespan=lifespan,
        version="1.0.0",
    )


app = create_app()

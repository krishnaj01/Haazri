from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import routers
from app.core.config import Settings, get_settings
from app.services.clients import AcademicClient, AuthClient, SessionClient
from common.app_factory import create_service_app
from common.internal import InternalClient


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        token = settings.internal_token.get_secret_value()
        owned: list[InternalClient] = []
        if not hasattr(app.state, "auth_client"):
            owned.append(InternalClient(settings.auth_service_url, token))
            app.state.auth_client = AuthClient(owned[-1])
        if not hasattr(app.state, "session_client"):
            owned.append(InternalClient(settings.session_service_url, token))
            app.state.session_client = SessionClient(owned[-1])
        if not hasattr(app.state, "academic_client"):
            owned.append(InternalClient(settings.academic_service_url, token))
            app.state.academic_client = AcademicClient(owned[-1])
        try:
            yield
        finally:
            for client in owned:
                await client.aclose()

    return create_service_app(
        settings,
        title="Attendance Service",
        routers=routers,
        extra_lifespan=lifespan,
        version="1.0.0",
    )


app = create_app()

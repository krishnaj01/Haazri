import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import routers
from app.core.config import Settings, get_settings
from app.services.clients import AcademicClient, AttendanceClient
from app.services.qr import SecretBox
from app.services.sweeper import Sweeper
from common.app_factory import create_service_app
from common.internal import InternalClient
from common.logging import get_logger

log = get_logger(__name__)


def build_secret_box(settings: Settings) -> SecretBox:
    key = settings.qr_encryption_key.get_secret_value()
    if not key:
        if settings.is_prod:
            raise RuntimeError("QR_ENCRYPTION_KEY must be set in production")
        log.warning("qr_encryption_key_missing_using_ephemeral_key")
        key = SecretBox.generate_key()
    return SecretBox(key)


def create_app(settings: Settings | None = None, *, run_sweeper: bool = True) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        token = settings.internal_token.get_secret_value()
        owned: list[InternalClient] = []
        if not hasattr(app.state, "academic_client"):
            client = InternalClient(settings.academic_service_url, token)
            owned.append(client)
            app.state.academic_client = AcademicClient(client)
        if not hasattr(app.state, "attendance_client"):
            client = InternalClient(settings.attendance_service_url, token)
            owned.append(client)
            app.state.attendance_client = AttendanceClient(client)
        task = asyncio.create_task(Sweeper(app).loop()) if run_sweeper else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            for c in owned:
                await c.aclose()

    app = create_service_app(
        settings, title="Session Service", routers=routers, extra_lifespan=lifespan, version="1.0.0"
    )
    app.state.secret_box = build_secret_box(settings)
    return app


app = create_app()

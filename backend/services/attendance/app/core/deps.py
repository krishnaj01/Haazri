from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.services.clients import AcademicGateway, AuthGateway, SessionGateway
from app.services.manual_service import ManualService
from app.services.report_service import ReportService
from app.services.scan_service import ScanService
from app.services.stats_service import StatsService
from common.db import get_db
from common.redis import get_redis

DbSession = Annotated[AsyncSession, Depends(get_db)]
RedisClient = Annotated[Redis, Depends(get_redis)]


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_auth(request: Request) -> AuthGateway:
    return request.app.state.auth_client  # type: ignore[no-any-return]


def get_sessions(request: Request) -> SessionGateway:
    return request.app.state.session_client  # type: ignore[no-any-return]


def get_academic(request: Request) -> AcademicGateway:
    return request.app.state.academic_client  # type: ignore[no-any-return]


def scan_service(
    db: DbSession,
    redis: RedisClient,
    settings: Settings = Depends(get_settings_dep),
    auth: AuthGateway = Depends(get_auth),
    sessions: SessionGateway = Depends(get_sessions),
) -> ScanService:
    return ScanService(db, redis, settings, auth, sessions)


def report_service(
    db: DbSession,
    auth: AuthGateway = Depends(get_auth),
    sessions: SessionGateway = Depends(get_sessions),
    academic: AcademicGateway = Depends(get_academic),
) -> ReportService:
    return ReportService(db, auth, sessions, academic)


def stats_service(
    db: DbSession,
    settings: Settings = Depends(get_settings_dep),
    auth: AuthGateway = Depends(get_auth),
    sessions: SessionGateway = Depends(get_sessions),
    academic: AcademicGateway = Depends(get_academic),
) -> StatsService:
    return StatsService(db, settings, auth, sessions, academic)


def manual_service(
    db: DbSession,
    redis: RedisClient,
    auth: AuthGateway = Depends(get_auth),
    sessions: SessionGateway = Depends(get_sessions),
    academic: AcademicGateway = Depends(get_academic),
) -> ManualService:
    return ManualService(db, redis, auth, sessions, academic)


Scans = Annotated[ScanService, Depends(scan_service)]
Manual = Annotated[ManualService, Depends(manual_service)]
Stats = Annotated[StatsService, Depends(stats_service)]
Reports = Annotated[ReportService, Depends(report_service)]

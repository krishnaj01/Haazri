from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.services.clients import AuthDirectory
from app.services.course_service import CourseService
from app.services.qr import SecretBox
from app.services.session_service import SessionService
from common.db import get_db
from common.redis import get_redis

DbSession = Annotated[AsyncSession, Depends(get_db)]
RedisClient = Annotated[Redis, Depends(get_redis)]


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_auth_client(request: Request) -> AuthDirectory:
    return request.app.state.auth_client  # type: ignore[no-any-return]


def get_box(request: Request) -> SecretBox:
    return request.app.state.secret_box  # type: ignore[no-any-return]


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


def course_service(db: DbSession, auth: AuthDirectory = Depends(get_auth_client)) -> CourseService:
    return CourseService(db, auth)


def session_service(
    db: DbSession, redis: RedisClient, settings: SettingsDep, box: SecretBox = Depends(get_box)
) -> SessionService:
    return SessionService(db, redis, settings, box)


Courses = Annotated[CourseService, Depends(course_service)]
Sessions = Annotated[SessionService, Depends(session_service)]

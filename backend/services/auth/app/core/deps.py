"""Typed dependency aliases + service providers for the auth service routes."""

from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import User
from app.repositories.users import UserRepository
from app.services.auth_flow import AuthFlowService
from app.services.device_service import DeviceService
from app.services.google_oidc import OIDCProvider
from app.services.tokens import TokenService
from app.services.user_admin import UserAdminService
from app.services.webauthn_service import WebAuthnService
from common.db import get_db
from common.redis import get_redis
from common.security.deps import CurrentUser, get_current_user, permitted
from common.security.jwt import JWTIssuer

DbSession = Annotated[AsyncSession, Depends(get_db)]
RedisClient = Annotated[Redis, Depends(get_redis)]


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


def get_issuer(request: Request) -> JWTIssuer:
    issuer: JWTIssuer = request.app.state.jwt_issuer
    return issuer


def get_oidc(request: Request) -> OIDCProvider:
    oidc: OIDCProvider = request.app.state.oidc
    return oidc


def token_service(
    db: DbSession, settings: SettingsDep, issuer: JWTIssuer = Depends(get_issuer)
) -> TokenService:
    return TokenService(db, issuer, settings)


Tokens = Annotated[TokenService, Depends(token_service)]


def auth_flow_service(
    db: DbSession,
    redis: RedisClient,
    settings: SettingsDep,
    tokens: Tokens,
    oidc: OIDCProvider = Depends(get_oidc),
) -> AuthFlowService:
    return AuthFlowService(db, redis, settings, oidc, tokens)


def webauthn_service(db: DbSession, redis: RedisClient, settings: SettingsDep) -> WebAuthnService:
    return WebAuthnService(db, redis, settings)


WebAuthnSvc = Annotated[WebAuthnService, Depends(webauthn_service)]


def device_service(db: DbSession, webauthn: WebAuthnSvc, settings: SettingsDep) -> DeviceService:
    return DeviceService(db, webauthn, settings)


def user_admin_service(db: DbSession) -> UserAdminService:
    return UserAdminService(db)


AuthFlow = Annotated[AuthFlowService, Depends(auth_flow_service)]
Devices = Annotated[DeviceService, Depends(device_service)]
UserAdmin = Annotated[UserAdminService, Depends(user_admin_service)]
AnyUser = Annotated[CurrentUser, Depends(get_current_user)]


async def current_db_user(db: DbSession, user: AnyUser) -> User:
    """The authenticated user's fresh DB row (status may have changed since the token)."""
    return await UserRepository(db).get_or_404(user.id)


DbUser = Annotated[User, Depends(current_db_user)]


__all__ = ["permitted"]

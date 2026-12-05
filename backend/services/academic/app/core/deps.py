from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.services.clients import AuthDirectory, SessionDirectory
from app.services.imports import ImportService
from app.services.offering_service import OfferingService
from app.services.profile_service import ProfileService
from app.services.structure_service import StructureService
from common.db import get_db

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_auth(request: Request) -> AuthDirectory:
    return request.app.state.auth_client  # type: ignore[no-any-return]


def get_sessions(request: Request) -> SessionDirectory:
    return request.app.state.session_client  # type: ignore[no-any-return]


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
Auth = Annotated[AuthDirectory, Depends(get_auth)]


def structure_service(db: DbSession) -> StructureService:
    return StructureService(db)


def offering_service(
    db: DbSession, auth: Auth, sessions: SessionDirectory = Depends(get_sessions)
) -> OfferingService:
    return OfferingService(db, auth, sessions)


def profile_service(db: DbSession, auth: Auth, settings: SettingsDep) -> ProfileService:
    return ProfileService(db, auth, settings.institution)


def import_service(db: DbSession, auth: Auth, settings: SettingsDep) -> ImportService:
    return ImportService(db, auth, settings)


Structure = Annotated[StructureService, Depends(structure_service)]
Offerings = Annotated[OfferingService, Depends(offering_service)]
Profiles = Annotated[ProfileService, Depends(profile_service)]
Imports = Annotated[ImportService, Depends(import_service)]

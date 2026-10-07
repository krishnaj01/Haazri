import uuid
from datetime import datetime

from common.schemas import APIModel
from common.security.rbac import Role, UserStatus


class UserPublic(APIModel):
    id: uuid.UUID
    email: str
    name: str
    avatar_url: str | None
    role: Role | None
    status: UserStatus


class UserDetail(UserPublic):
    devices_used: int
    status_reason: str | None
    approved_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime


class MeResponse(UserDetail):
    permissions: list[str]
    has_active_device: bool

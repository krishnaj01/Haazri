import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, str_enum
from common.db import TimestampMixin, UUIDPrimaryKeyMixin
from common.security.rbac import Role, UserStatus


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    avatar_url: Mapped[str | None] = mapped_column(String(1024))
    role: Mapped[Role | None] = mapped_column(str_enum(Role, "role"))
    status: Mapped[UserStatus] = mapped_column(
        str_enum(UserStatus, "status"), default=UserStatus.ONBOARDING, index=True
    )
    # Number of attendance credentials this student has ever registered (device history).
    devices_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    approved_by: Mapped[uuid.UUID | None]
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_reason: Mapped[str | None] = mapped_column(String(500))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

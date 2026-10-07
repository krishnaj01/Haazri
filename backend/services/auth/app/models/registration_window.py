import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from common.db import UUIDPrimaryKeyMixin


class RegistrationWindow(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    """Time-boxed permission for a student to register a replacement device."""

    __tablename__ = "registration_windows"

    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    opened_by: Mapped[uuid.UUID]
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(500))

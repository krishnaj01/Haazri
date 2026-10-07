import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, str_enum
from common.db import UUIDPrimaryKeyMixin


class CredentialStatus(StrEnum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"


class WebAuthnCredential(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    """A student's attendance passkey. Rows are never deleted: they are the device history."""

    __tablename__ = "webauthn_credentials"
    __table_args__ = (
        # At most one ACTIVE attendance credential per student (PDF §7.2).
        Index(
            "uq_webauthn_credentials_one_active",
            "student_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index("ix_webauthn_credentials_student_registered", "student_id", "registered_at"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    credential_id: Mapped[str] = mapped_column(String(1024), unique=True)  # base64url
    public_key: Mapped[bytes] = mapped_column(LargeBinary)
    aaguid: Mapped[str | None] = mapped_column(String(64))
    sign_count: Mapped[int] = mapped_column(Integer, default=0)
    transports: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list)
    device_type: Mapped[str | None] = mapped_column(String(32))
    backed_up: Mapped[bool] = mapped_column(Boolean, default=False)
    device_label: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[CredentialStatus] = mapped_column(
        str_enum(CredentialStatus, "credential_status"), default=CredentialStatus.ACTIVE
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None]
    revocation_reason: Mapped[str | None] = mapped_column(String(500))

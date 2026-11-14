import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Index, String, Uuid, func, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, str_enum
from common.db import UUIDPrimaryKeyMixin


class SessionStatus(StrEnum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    FINAL_VERIFICATION = "FINAL_VERIFICATION"
    CLOSED = "CLOSED"


LIVE_STATUSES = (SessionStatus.ACTIVE, SessionStatus.FINAL_VERIFICATION)


class LectureSession(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "lecture_sessions"
    __table_args__ = (
        # One open (non-CLOSED) lecture per course offering at a time.
        Index(
            "uq_lecture_sessions_one_open_per_offering",
            "offering_id",
            unique=True,
            postgresql_where=text("status <> 'CLOSED'"),
        ),
        Index("ix_lecture_sessions_status_final_expiry", "status", "final_verification_expires_at"),
    )

    # The course offering (academic service). Display fields and the professors allowed to
    # run the lecture are copied in at creation, so reads never need a cross-service call.
    offering_id: Mapped[uuid.UUID] = mapped_column(index=True)
    course_code: Mapped[str] = mapped_column(String(32))
    course_name: Mapped[str] = mapped_column(String(200))
    semester_name: Mapped[str] = mapped_column(String(100))
    professor_id: Mapped[uuid.UUID] = mapped_column(index=True)  # who created it
    professor_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid()))
    # False (default): only students enrolled in the offering may mark attendance.
    open_to_all: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    status: Mapped[SessionStatus] = mapped_column(
        str_enum(SessionStatus, "session_status"), default=SessionStatus.CREATED
    )
    qr_secret: Mapped[str] = mapped_column(String(512))  # Fernet-encrypted HMAC key
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Server-recorded phase boundaries; scan validity is judged against these (plan §3.5).
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The check-in (START) QR is shown and accepted until this instant; reopening check-in
    # moves it forward. Null before the lecture starts.
    check_in_closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    final_verification_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set once attendance-service has expired leftover TEMPORARY records.
    attendance_finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def is_live(self) -> bool:
        return self.status in LIVE_STATUSES

    def check_in_open(self, at: datetime) -> bool:
        """START QR is on screen: lecture ACTIVE and inside the current check-in window."""
        return (
            self.status == SessionStatus.ACTIVE
            and self.check_in_closes_at is not None
            and at < self.check_in_closes_at
        )

    def qr_visible(self, at: datetime) -> bool:
        return self.status == SessionStatus.FINAL_VERIFICATION or self.check_in_open(at)

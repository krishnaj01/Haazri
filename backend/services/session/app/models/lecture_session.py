import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, str_enum
from app.models.course import Course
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
        # One open (non-CLOSED) lecture per course at a time.
        Index(
            "uq_lecture_sessions_one_open_per_course",
            "course_id",
            unique=True,
            postgresql_where=text("status <> 'CLOSED'"),
        ),
        Index("ix_lecture_sessions_status_final_expiry", "status", "final_verification_expires_at"),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), index=True
    )
    professor_id: Mapped[uuid.UUID] = mapped_column(index=True)
    room: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[SessionStatus] = mapped_column(
        str_enum(SessionStatus, "session_status"), default=SessionStatus.CREATED
    )
    qr_secret: Mapped[str] = mapped_column(String(512))  # Fernet-encrypted HMAC key
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Server-recorded phase boundaries; scan validity is judged against these (plan §3.5).
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    final_verification_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set once attendance-service has expired leftover TEMPORARY records.
    attendance_finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    course: Mapped[Course] = relationship(lazy="joined", innerjoin=True)

    @property
    def is_live(self) -> bool:
        return self.status in LIVE_STATUSES

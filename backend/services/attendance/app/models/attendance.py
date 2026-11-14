import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, str_enum
from common.db import UUIDPrimaryKeyMixin


class AttendanceStatus(StrEnum):
    TEMPORARY = "TEMPORARY"
    CONFIRMED = "CONFIRMED"
    EXPIRED = "EXPIRED"


class AttendanceSource(StrEnum):
    SCAN = "SCAN"  # QR + passkey (START, then FINAL)
    MANUAL = "MANUAL"  # added by a professor by roll number, CONFIRMED directly


class Attendance(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    """The authoritative record binding a student's START and FINAL scans (PDF §6).

    NOT_STARTED is the absence of a row. A row's existence is what "consumed" means for a
    student's START scan; `confirmed_at` is what it means for FINAL.
    """

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("student_id", "lecture_session_id", name="uq_attendance_student_session"),
        Index("ix_attendance_session_status", "lecture_session_id", "status"),
        Index("ix_attendance_student_started", "student_id", "started_at"),
        # Every SCAN row carries its scan evidence; MANUAL rows have none.
        CheckConstraint(
            "source <> 'SCAN' OR (credential_id IS NOT NULL AND start_token_hash IS NOT NULL "
            "AND start_scanned_at IS NOT NULL AND start_received_at IS NOT NULL)",
            name="scan_evidence",
        ),
    )

    student_id: Mapped[uuid.UUID]
    lecture_session_id: Mapped[uuid.UUID]
    offering_id: Mapped[uuid.UUID] = mapped_column(index=True)
    # Null for MANUAL rows (no scan, no device).
    credential_id: Mapped[uuid.UUID | None]
    status: Mapped[AttendanceStatus] = mapped_column(
        str_enum(AttendanceStatus, "attendance_status"), default=AttendanceStatus.TEMPORARY
    )
    source: Mapped[AttendanceSource] = mapped_column(
        str_enum(AttendanceSource, "attendance_source"),
        default=AttendanceSource.SCAN,
        server_default=AttendanceSource.SCAN.value,
    )
    # The professor who added (MANUAL) or confirmed by hand (upgraded a scanned row).
    marked_by: Mapped[uuid.UUID | None]
    start_token_hash: Mapped[str | None] = mapped_column(String(64))
    final_token_hash: Mapped[str | None] = mapped_column(String(64))
    # Client-reported scan time vs. server receive time, for both phases (plan §3.5).
    start_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    start_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    final_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    final_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AttendanceEvent(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "attendance_events"

    attendance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attendance.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(48))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    challenge_id: Mapped[str | None] = mapped_column(String(128))
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict)

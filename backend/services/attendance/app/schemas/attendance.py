import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field

from app.models import AttendanceSource, AttendanceStatus
from common.schemas import APIModel

Phase = Literal["START", "FINAL"]


class ScanOptionsRequest(APIModel):
    qr_token: str = Field(min_length=10, max_length=2048)
    scanned_at: int = Field(
        gt=0, description="Epoch ms when the camera decoded the QR (client clock)"
    )


class ScanOutcome(StrEnum):
    CHALLENGE = "challenge"  # complete WebAuthn next
    MARKED = "marked"  # START accepted -> TEMPORARY
    CONFIRMED = "confirmed"  # FINAL accepted -> CONFIRMED
    ALREADY_MARKED = "already_marked"
    ALREADY_CONFIRMED = "already_confirmed"


class SessionBrief(APIModel):
    id: uuid.UUID
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    semester_name: str = ""
    open_to_all: bool = False
    status: str
    started_at: datetime | None = None
    ended_at: datetime | None = None
    closed_at: datetime | None = None


class AttendanceOut(APIModel):
    id: uuid.UUID
    student_id: uuid.UUID
    lecture_session_id: uuid.UUID
    offering_id: uuid.UUID
    status: AttendanceStatus
    source: AttendanceSource = AttendanceSource.SCAN
    marked_by: uuid.UUID | None = None
    start_scanned_at: datetime | None
    started_at: datetime
    final_scanned_at: datetime | None
    confirmed_at: datetime | None
    expired_at: datetime | None


class ScanOptionsResponse(APIModel):
    outcome: ScanOutcome
    session_id: uuid.UUID
    phase: Phase
    options: dict[str, Any] | None = None
    record: AttendanceOut | None = None
    expires_in: int | None = None


class ScanVerifyRequest(APIModel):
    session_id: uuid.UUID
    phase: Phase
    assertion: dict[str, Any]
    device_info: dict[str, str] | None = Field(default=None, max_length=10)


class ScanVerifyResponse(APIModel):
    outcome: ScanOutcome
    record: AttendanceOut


class MyAttendance(AttendanceOut):
    session: SessionBrief | None = None


class CourseSummary(APIModel):
    """Per course offering the student is enrolled in or has attended."""

    offering_id: uuid.UUID
    course_code: str
    course_name: str
    semester: str
    enrolled: bool
    lectures_held: int
    confirmed: int
    expired: int
    temporary: int
    percentage: float


class StudentRef(APIModel):
    id: uuid.UUID
    name: str
    email: str
    avatar_url: str | None = None  # Google photo, from auth


class SessionAttendanceRow(AttendanceOut):
    student: StudentRef | None = None


class Counts(APIModel):
    temporary: int = 0
    confirmed: int = 0
    expired: int = 0


class SessionAttendance(APIModel):
    session: SessionBrief
    counts: Counts
    records: list[SessionAttendanceRow]
    absent: list[StudentRef] = []  # enrolled students with no record for this lecture


class ManualMarkRequest(APIModel):
    """Roll numbers to mark present (CONFIRMED). Trimmed, case-insensitive, duplicates ignored."""

    roll_nos: list[str] = Field(min_length=1, max_length=200)


class ManualOutcome(StrEnum):
    MARKED = "marked"  # new CONFIRMED row
    CONFIRMED = "confirmed"  # an existing check-in (TEMPORARY / EXPIRED) confirmed by hand
    ALREADY_CONFIRMED = "already_confirmed"
    NOT_FOUND = "not_found"  # no student has this roll number
    NOT_ENROLLED = "not_enrolled"  # student exists but isn't enrolled (lecture not open to all)


class ManualMarkResult(APIModel):
    roll_no: str
    outcome: ManualOutcome
    student: StudentRef | None = None


class ManualMarkResponse(APIModel):
    results: list[ManualMarkResult]
    counts: Counts

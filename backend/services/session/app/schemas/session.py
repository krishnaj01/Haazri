import uuid
from datetime import datetime

from pydantic import Field

from app.models import SessionStatus
from app.services.qr import QRPhase
from common.schemas import APIModel


class SessionCreate(APIModel):
    offering_id: uuid.UUID
    open_to_all: bool = Field(
        default=False, description="Let any student mark attendance, not only those enrolled"
    )


class SessionEnd(APIModel):
    final_window_seconds: int | None = Field(default=None, ge=1)


class SessionOut(APIModel):
    id: uuid.UUID
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    semester_name: str
    professor_id: uuid.UUID
    professor_ids: list[uuid.UUID]
    open_to_all: bool
    status: SessionStatus
    created_at: datetime
    started_at: datetime | None
    check_in_closes_at: datetime | None = None
    ended_at: datetime | None
    final_verification_expires_at: datetime | None
    closed_at: datetime | None


class QROut(APIModel):
    token: str
    url: str
    phase: QRPhase
    issued_at: int  # epoch ms
    expires_at: int  # epoch ms
    rotation_seconds: int
    server_time: int  # epoch ms, lets the client correct its countdown for clock drift


class WSTicket(APIModel):
    ticket: str
    expires_in: int


class QRValidateRequest(APIModel):
    token: str = Field(max_length=2048)
    student_id: uuid.UUID
    scanned_at: int = Field(description="Client-recorded scan time, epoch ms")
    received_at: int = Field(description="Server time the scan first reached the backend, epoch ms")


class QRValidateResponse(APIModel):
    session_id: uuid.UUID
    offering_id: uuid.UUID
    professor_id: uuid.UUID
    phase: QRPhase
    qr_fingerprint: str


class SessionLookupRequest(APIModel):
    ids: list[uuid.UUID] = Field(max_length=500)


class OfferingStatsRequest(APIModel):
    offering_ids: list[uuid.UUID] = Field(max_length=1000)


class OfferingStats(APIModel):
    offering_id: uuid.UUID
    lectures_held: int  # CLOSED lectures — the denominator for attendance percentages


class HeldLectureQuery(APIModel):
    """Closed lectures for reports. No offering filter = every offering (admin overview)."""

    offering_ids: list[uuid.UUID] | None = Field(default=None, max_length=1000)
    professor_id: uuid.UUID | None = None
    since: datetime | None = None


class HeldLecture(APIModel):
    id: uuid.UUID
    offering_id: uuid.UUID
    course_code: str
    course_name: str
    started_at: datetime
    closed_at: datetime | None


class LectureCount(APIModel):
    count: int

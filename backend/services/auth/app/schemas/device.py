import uuid
from datetime import datetime

from pydantic import Field

from app.models import CredentialStatus, DeviceRequestStatus
from app.schemas.user import UserPublic
from common.schemas import APIModel


class CredentialOut(APIModel):
    id: uuid.UUID
    device_label: str | None
    status: CredentialStatus
    device_type: str | None
    backed_up: bool
    registered_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    revoked_by: uuid.UUID | None
    revocation_reason: str | None


class RegistrationWindowOut(APIModel):
    id: uuid.UUID
    opened_at: datetime
    expires_at: datetime
    reason: str | None


class DeviceRequestOut(APIModel):
    id: uuid.UUID
    student_id: uuid.UUID
    reason: str
    status: DeviceRequestStatus
    created_at: datetime
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    review_note: str | None


class DeviceRequestWithStudent(DeviceRequestOut):
    student: UserPublic
    devices_used: int


class DeviceHistory(APIModel):
    student: UserPublic
    devices_used: int
    active: CredentialOut | None
    history: list[CredentialOut]


class MyDevices(APIModel):
    devices_used: int
    active: CredentialOut | None
    history: list[CredentialOut]
    pending_request: DeviceRequestOut | None
    open_window: RegistrationWindowOut | None
    can_register: bool


class ChangeRequestCreate(APIModel):
    reason: str = Field(min_length=5, max_length=500)


class ReviewDecision(APIModel):
    note: str | None = Field(default=None, max_length=500)


class RevokeRequest(APIModel):
    reason: str = Field(min_length=3, max_length=500)


class OpenWindowRequest(APIModel):
    student_id: uuid.UUID
    hours: int | None = Field(default=None, ge=1, le=168)
    reason: str | None = Field(default=None, max_length=500)

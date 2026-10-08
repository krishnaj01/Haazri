import uuid
from datetime import datetime

from pydantic import Field

from app.models import CredentialStatus, DeviceRequestStatus
from app.schemas.user import UserPublic
from common.schemas import APIModel
from common.security.rbac import Role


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
    reviewer_id: uuid.UUID | None
    reason: str
    status: DeviceRequestStatus
    created_at: datetime
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    review_note: str | None


class ReviewerOut(APIModel):
    """A professor or admin a student can address a device-change request to."""

    id: uuid.UUID
    name: str
    email: str
    role: Role


class MyDeviceRequest(DeviceRequestOut):
    reviewer: ReviewerOut | None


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
    pending_request: MyDeviceRequest | None
    open_window: RegistrationWindowOut | None
    can_register: bool


class ChangeRequestCreate(APIModel):
    reason: str = Field(min_length=5, max_length=500)
    reviewer_id: uuid.UUID


class ReviewDecision(APIModel):
    note: str | None = Field(default=None, max_length=500)


class RevokeRequest(APIModel):
    reason: str = Field(min_length=3, max_length=500)


class OpenWindowRequest(APIModel):
    student_id: uuid.UUID
    hours: int | None = Field(default=None, ge=1, le=168)
    reason: str | None = Field(default=None, max_length=500)

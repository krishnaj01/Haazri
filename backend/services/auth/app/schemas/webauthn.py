import uuid
from typing import Any

from pydantic import Field

from common.schemas import APIModel


class RegistrationVerifyRequest(APIModel):
    credential: dict[str, Any]
    device_label: str | None = Field(default=None, max_length=120)


class AssertionOptionsRequest(APIModel):
    student_id: uuid.UUID


class AssertionOptionsResponse(APIModel):
    options: dict[str, Any]
    challenge: str  # base64url; the caller stores it and passes it back to /verify


class AssertionVerifyRequest(APIModel):
    student_id: uuid.UUID
    credential: dict[str, Any]
    expected_challenge: str


class AssertionVerifyResponse(APIModel):
    credential_id: uuid.UUID
    sign_count: int

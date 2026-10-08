import uuid
from typing import Literal

from pydantic import Field

from common.schemas import APIModel
from common.security.rbac import Role


class EmailLookupRequest(APIModel):
    emails: list[str] = Field(max_length=10_000)


class ProvisionUser(APIModel):
    """Admins upload only the email (+ role). Name and avatar come from Google at sign-in."""

    email: str = Field(max_length=320)
    role: Literal[Role.STUDENT, Role.PROFESSOR]


class ProvisionRequest(APIModel):
    users: list[ProvisionUser] = Field(max_length=10_000)
    actor_id: uuid.UUID
    actor_role: Role
    dry_run: bool = False


class ProvisionError(APIModel):
    index: int
    email: str
    code: str
    message: str


class ProvisionResult(APIModel):
    index: int
    email: str
    id: uuid.UUID | None  # None on a dry run for users that do not exist yet
    outcome: Literal["created", "activated", "unchanged"]


class ProvisionResponse(APIModel):
    committed: bool
    results: list[ProvisionResult]
    errors: list[ProvisionError]

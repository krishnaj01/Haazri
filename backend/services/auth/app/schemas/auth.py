from typing import Literal

from pydantic import Field

from app.schemas.user import MeResponse
from common.schemas import APIModel
from common.security.rbac import Role


class RegisterRequest(APIModel):
    """First-login role choice. Admin can never be self-selected."""

    role: Literal[Role.STUDENT, Role.PROFESSOR]


class TokenResponse(APIModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int = Field(description="Access token lifetime in seconds")
    user: MeResponse

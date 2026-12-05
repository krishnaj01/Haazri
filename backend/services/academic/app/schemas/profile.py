import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.offering import OfferingOut
from app.schemas.structure import DepartmentRef
from common.schemas import APIModel
from common.security.rbac import Role


class ProfileUpsert(APIModel):
    """Admin edit of one person's academic data. Required fields depend on the role."""

    department_id: uuid.UUID | None = None
    roll_no: str | None = Field(default=None, min_length=1, max_length=32)
    # A code from `institution.programs`, checked by ProfileService.
    program: str | None = Field(default=None, min_length=1, max_length=24)
    batch_year: int | None = Field(default=None, ge=1990, le=2100)
    designation: str | None = Field(default=None, min_length=1, max_length=100)


class ProfileOut(APIModel):
    user_id: uuid.UUID
    email: str
    name: str = ""  # filled from auth (Google name) by ProfileService.to_out
    avatar_url: str | None = None  # likewise from auth
    role: Role
    department: DepartmentRef | None
    roll_no: str | None
    program: str | None
    batch_year: int | None
    designation: str | None
    updated_at: datetime


class MyAcademics(APIModel):
    profile: ProfileOut | None
    offerings: list[OfferingOut]  # enrolled (students) or teaching (professors)

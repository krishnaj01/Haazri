import uuid
from datetime import datetime

from pydantic import Field, field_validator

from common.schemas import APIModel


class ProfessorRef(APIModel):
    id: uuid.UUID
    name: str
    email: str


class CourseCreate(APIModel):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Za-z0-9\-_ ]+$")
    name: str = Field(min_length=2, max_length=200)
    semester: str = Field(min_length=2, max_length=64)
    professor_id: uuid.UUID

    @field_validator("code")
    @classmethod
    def normalise_code(cls, v: str) -> str:
        return v.strip().upper()


class CourseUpdate(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    semester: str | None = Field(default=None, min_length=2, max_length=64)
    professor_id: uuid.UUID | None = None
    is_active: bool | None = None


class CourseOut(APIModel):
    id: uuid.UUID
    code: str
    name: str
    semester: str
    professor_id: uuid.UUID
    is_active: bool
    created_at: datetime
    professor: ProfessorRef | None = None

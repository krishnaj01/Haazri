import uuid
from datetime import date, datetime

from pydantic import Field, model_validator

from app.schemas.common import Code, ShortCode, Text
from common.schemas import APIModel


# ---- departments ------------------------------------------------------------------------
class DepartmentCreate(APIModel):
    code: ShortCode
    name: Text


class DepartmentUpdate(APIModel):
    name: Text | None = None


class DepartmentOut(APIModel):
    id: uuid.UUID
    code: str
    name: str
    created_at: datetime


class DepartmentRef(APIModel):
    id: uuid.UUID
    code: str
    name: str


# ---- semesters --------------------------------------------------------------------------
class SemesterCreate(APIModel):
    code: Code
    name: Text
    start_date: date
    end_date: date
    is_current: bool = False

    @model_validator(mode="after")
    def _dates(self) -> "SemesterCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self


class SemesterUpdate(APIModel):
    name: Text | None = None
    start_date: date | None = None
    end_date: date | None = None


class SemesterOut(APIModel):
    id: uuid.UUID
    code: str
    name: str
    start_date: date
    end_date: date
    is_current: bool
    created_at: datetime


class SemesterRef(APIModel):
    id: uuid.UUID
    code: str
    name: str
    is_current: bool


# ---- course catalog ---------------------------------------------------------------------
class CourseCreate(APIModel):
    code: Code
    name: Text
    department_id: uuid.UUID | None = None
    credits: int | None = Field(default=None, ge=0, le=40)


class CourseUpdate(APIModel):
    name: Text | None = None
    department_id: uuid.UUID | None = None
    credits: int | None = Field(default=None, ge=0, le=40)
    is_active: bool | None = None


class CourseOut(APIModel):
    id: uuid.UUID
    code: str
    name: str
    credits: int | None
    is_active: bool
    department: DepartmentRef | None
    created_at: datetime
    offerings_count: int = 0

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, model_validator

from app.models import EnrollmentSource
from app.schemas.structure import DepartmentRef, SemesterRef
from common.schemas import APIModel

# Required attendance % for one offering.
Threshold = Annotated[float, Field(gt=0, le=100)]


class PersonRef(APIModel):
    id: uuid.UUID
    name: str
    email: str
    avatar_url: str | None = None  # Google photo, from auth (never stored here)


class OfferingProfessorOut(PersonRef):
    is_primary: bool


class CourseRef(APIModel):
    id: uuid.UUID
    code: str
    name: str
    credits: int | None
    department: DepartmentRef | None


class OfferingCreate(APIModel):
    course_id: uuid.UUID
    semester_id: uuid.UUID
    professor_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    primary_professor_id: uuid.UUID | None = None  # defaults to the first professor
    attendance_threshold: Threshold | None = None  # None = the global threshold

    @model_validator(mode="after")
    def _primary_in_list(self) -> "OfferingCreate":
        if len(set(self.professor_ids)) != len(self.professor_ids):
            raise ValueError("professor_ids must be unique")
        if self.primary_professor_id and self.primary_professor_id not in self.professor_ids:
            raise ValueError("primary_professor_id must be one of professor_ids")
        return self


class OfferingProfessorsSet(APIModel):
    professor_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    primary_professor_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _primary_in_list(self) -> "OfferingProfessorsSet":
        if len(set(self.professor_ids)) != len(self.professor_ids):
            raise ValueError("professor_ids must be unique")
        if self.primary_professor_id and self.primary_professor_id not in self.professor_ids:
            raise ValueError("primary_professor_id must be one of professor_ids")
        return self


class OfferingUpdate(APIModel):
    is_active: bool | None = None
    # Send null to fall back to the global threshold; leave out to keep the current value.
    attendance_threshold: Threshold | None = None


class OfferingOut(APIModel):
    id: uuid.UUID
    course: CourseRef
    semester: SemesterRef
    is_active: bool
    attendance_threshold: float | None
    professors: list[OfferingProfessorOut]
    enrolled_count: int
    created_at: datetime


class EnrollRequest(APIModel):
    student_ids: list[uuid.UUID] = Field(min_length=1, max_length=1000)


class EnrollResult(APIModel):
    added: int
    already_enrolled: int


class StudentBrief(APIModel):
    roll_no: str | None
    program: str | None
    batch_year: int | None
    department: DepartmentRef | None


class EnrollmentOut(APIModel):
    student_id: uuid.UUID
    name: str
    email: str
    avatar_url: str | None = None
    source: EnrollmentSource
    enrolled_at: datetime
    profile: StudentBrief | None


# ---- internal (session / attendance services) --------------------------------------------
class OfferingBrief(APIModel):
    id: uuid.UUID
    course_code: str
    course_name: str
    semester_code: str
    semester_name: str
    is_active: bool  # offering AND catalog course active
    professor_ids: list[uuid.UUID]
    primary_professor_id: uuid.UUID | None
    attendance_threshold: float | None = None  # None = the global threshold


class OfferingLookupRequest(APIModel):
    ids: list[uuid.UUID] = Field(max_length=1000)


class EnrollmentCheck(APIModel):
    offering_id: uuid.UUID
    student_id: uuid.UUID


class EnrollmentCheckResult(APIModel):
    enrolled: bool


class StudentOfferings(APIModel):
    offering_ids: list[uuid.UUID]


class Roster(APIModel):
    student_ids: list[uuid.UUID]


class RollLookupRequest(APIModel):
    roll_nos: list[str] = Field(min_length=1, max_length=500)


class StudentByRoll(APIModel):
    roll_no: str
    student_id: uuid.UUID


class RollLookupResult(APIModel):
    """Students found, keyed by the normalised (trimmed, upper-case) roll number."""

    students: list[StudentByRoll]

"""Academic profile of a student or professor.

Identity stays in auth: the name (and avatar) come from Google at sign-in and are read from auth
when needed — the profile never stores them. `email` is the upload key admins provide.
"""

import uuid
from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, str_enum
from app.models.structure import Department
from common.db import TimestampMixin
from common.security.rbac import Role


class Program(StrEnum):
    BTECH = "BTECH"
    MTECH = "MTECH"
    MSC = "MSC"
    PHD = "PHD"


class AcademicProfile(TimestampMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    role: Mapped[Role] = mapped_column(str_enum(Role, "profile_role"), index=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    # Students
    roll_no: Mapped[str | None] = mapped_column(String(32), unique=True)
    program: Mapped[Program | None] = mapped_column(str_enum(Program, "program"), index=True)
    branch: Mapped[str | None] = mapped_column(String(100))
    batch_year: Mapped[int | None] = mapped_column(Integer, index=True)  # year of admission
    # Professors
    designation: Mapped[str | None] = mapped_column(String(100))

    department: Mapped[Department | None] = relationship(lazy="joined")

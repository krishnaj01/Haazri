"""A course taught in one semester, its professors and its enrolled students."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, str_enum
from app.models.structure import Course, Semester
from common.db import TimestampMixin, UUIDPrimaryKeyMixin


class CourseOffering(UUIDPrimaryKeyMixin, TimestampMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "course_offerings"
    __table_args__ = (
        UniqueConstraint("course_id", "semester_id"),
        CheckConstraint(
            "attendance_threshold > 0 AND attendance_threshold <= 100",
            name="attendance_threshold_range",
        ),
    )

    course_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), index=True
    )
    semester_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("semesters.id", ondelete="RESTRICT"), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Required attendance % for this offering; NULL = the global `attendance_threshold`.
    attendance_threshold: Mapped[float | None] = mapped_column(Numeric(5, 2, asdecimal=False))

    course: Mapped[Course] = relationship(lazy="joined", innerjoin=True)
    semester: Mapped[Semester] = relationship(lazy="joined", innerjoin=True)
    professors: Mapped[list["OfferingProfessor"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="OfferingProfessor.is_primary.desc()",
    )


class OfferingProfessor(Base):  # type: ignore[misc,valid-type]
    __tablename__ = "offering_professors"
    __table_args__ = (
        Index(
            "uq_offering_professors_one_primary",
            "offering_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
    )

    offering_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("course_offerings.id", ondelete="CASCADE"), primary_key=True
    )
    professor_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class EnrollmentSource(StrEnum):
    MANUAL = "MANUAL"
    API = "API"
    CSV = "CSV"


class Enrollment(UUIDPrimaryKeyMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("offering_id", "student_id"),)

    offering_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(index=True)
    source: Mapped[EnrollmentSource] = mapped_column(
        str_enum(EnrollmentSource, "enrollment_source"), default=EnrollmentSource.MANUAL
    )
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    enrolled_by: Mapped[uuid.UUID | None]
    note: Mapped[str | None] = mapped_column(String(200))

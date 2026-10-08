"""Departments, semesters and the course catalog."""

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from common.db import TimestampMixin, UUIDPrimaryKeyMixin


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "departments"

    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(200))


class Semester(UUIDPrimaryKeyMixin, TimestampMixin, Base):  # type: ignore[misc,valid-type]
    __tablename__ = "semesters"
    __table_args__ = (
        # At most one semester is "current" (the default everywhere in the UI).
        Index(
            "uq_semesters_one_current",
            "is_current",
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )

    code: Mapped[str] = mapped_column(String(32), unique=True)  # e.g. 2026-MONSOON
    name: Mapped[str] = mapped_column(String(100))  # e.g. Monsoon 2026
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):  # type: ignore[misc,valid-type]
    """Catalog entry. The same course is offered in many semesters (see CourseOffering)."""

    __tablename__ = "courses"

    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    credits: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    department: Mapped[Department | None] = relationship(lazy="joined")

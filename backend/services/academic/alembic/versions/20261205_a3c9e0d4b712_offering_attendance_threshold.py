"""course_offerings.attendance_threshold — optional per-offering required attendance %

Revision ID: a3c9e0d4b712
Revises: f7b2d9e4a611
Create Date: 2026-12-05 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3c9e0d4b712"
down_revision: str | None = "f7b2d9e4a611"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "course_offerings",
        sa.Column("attendance_threshold", sa.Numeric(precision=5, scale=2), nullable=True),
        schema="academic",
    )
    op.create_check_constraint(
        op.f("ck_course_offerings_attendance_threshold_range"),
        "course_offerings",
        "attendance_threshold > 0 AND attendance_threshold <= 100",
        schema="academic",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_course_offerings_attendance_threshold_range"),
        "course_offerings",
        type_="check",
        schema="academic",
    )
    op.drop_column("course_offerings", "attendance_threshold", schema="academic")

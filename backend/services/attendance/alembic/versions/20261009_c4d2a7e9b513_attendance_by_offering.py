"""attendance rows reference an academic course offering

Courses moved to the academic service; `course_id` becomes `offering_id`. Existing
attendance is wiped together with the lectures it belonged to (approved 2026-10-09).

Revision ID: c4d2a7e9b513
Revises: 6cb84e129968
Create Date: 2026-10-09 02:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c4d2a7e9b513"
down_revision: str | None = "6cb84e129968"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _swap(old: str, new: str) -> None:
    op.execute("DELETE FROM attendance.attendance_events")
    op.execute("DELETE FROM attendance.attendance")
    op.drop_index(
        op.f(f"ix_attendance_attendance_{old}"), table_name="attendance", schema="attendance"
    )
    op.alter_column("attendance", old, new_column_name=new, schema="attendance")
    op.create_index(
        op.f(f"ix_attendance_attendance_{new}"),
        "attendance",
        [new],
        unique=False,
        schema="attendance",
    )


def upgrade() -> None:
    _swap("course_id", "offering_id")


def downgrade() -> None:
    _swap("offering_id", "course_id")

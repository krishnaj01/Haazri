"""lectures belong to academic offerings

Courses moved to the academic service. Existing lectures are wiped (approved 2026-10-09);
attendance rows are wiped by the matching attendance migration.

Revision ID: 8e3c8707d106
Revises: b81f3c6d2e47
Create Date: 2026-10-09 01:41:09.952715
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "8e3c8707d106"
down_revision: str | None = "b81f3c6d2e47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM session.lecture_sessions")
    op.drop_constraint(
        op.f("fk_lecture_sessions_course_id_courses"),
        "lecture_sessions",
        schema="session",
        type_="foreignkey",
    )
    op.drop_index(
        op.f("uq_lecture_sessions_one_open_per_course"),
        table_name="lecture_sessions",
        schema="session",
    )
    op.drop_index(
        op.f("ix_session_lecture_sessions_course_id"),
        table_name="lecture_sessions",
        schema="session",
    )
    op.drop_column("lecture_sessions", "course_id", schema="session")
    op.drop_table("courses", schema="session")

    for column in (
        sa.Column("offering_id", sa.Uuid(), nullable=False),
        sa.Column("course_code", sa.String(length=32), nullable=False),
        sa.Column("course_name", sa.String(length=200), nullable=False),
        sa.Column("semester_name", sa.String(length=100), nullable=False),
        sa.Column("professor_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("open_to_all", sa.Boolean(), server_default="false", nullable=False),
    ):
        op.add_column("lecture_sessions", column, schema="session")
    op.create_index(
        op.f("ix_session_lecture_sessions_offering_id"),
        "lecture_sessions",
        ["offering_id"],
        unique=False,
        schema="session",
    )
    op.create_index(
        "uq_lecture_sessions_one_open_per_offering",
        "lecture_sessions",
        ["offering_id"],
        unique=True,
        schema="session",
        postgresql_where=sa.text("status <> 'CLOSED'"),
    )


def downgrade() -> None:
    op.execute("DELETE FROM session.lecture_sessions")
    op.drop_index(
        "uq_lecture_sessions_one_open_per_offering", table_name="lecture_sessions", schema="session"
    )
    op.drop_index(
        op.f("ix_session_lecture_sessions_offering_id"),
        table_name="lecture_sessions",
        schema="session",
    )
    for name in (
        "open_to_all",
        "professor_ids",
        "semester_name",
        "course_name",
        "course_code",
        "offering_id",
    ):
        op.drop_column("lecture_sessions", name, schema="session")
    op.create_table(
        "courses",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("semester", sa.String(length=64), nullable=False),
        sa.Column("professor_id", sa.Uuid(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses")),
        sa.UniqueConstraint("code", name=op.f("uq_courses_code")),
        schema="session",
    )
    op.create_index(
        op.f("ix_session_courses_semester"), "courses", ["semester"], unique=False, schema="session"
    )
    op.create_index(
        op.f("ix_session_courses_professor_id"),
        "courses",
        ["professor_id"],
        unique=False,
        schema="session",
    )
    op.add_column(
        "lecture_sessions", sa.Column("course_id", sa.Uuid(), nullable=False), schema="session"
    )
    op.create_foreign_key(
        op.f("fk_lecture_sessions_course_id_courses"),
        "lecture_sessions",
        "courses",
        ["course_id"],
        ["id"],
        source_schema="session",
        referent_schema="session",
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_session_lecture_sessions_course_id"),
        "lecture_sessions",
        ["course_id"],
        unique=False,
        schema="session",
    )
    op.create_index(
        op.f("uq_lecture_sessions_one_open_per_course"),
        "lecture_sessions",
        ["course_id"],
        unique=True,
        schema="session",
        postgresql_where=sa.text("status <> 'CLOSED'"),
    )

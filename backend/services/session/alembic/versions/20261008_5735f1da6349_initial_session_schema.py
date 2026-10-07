"""initial session schema

Revision ID: 5735f1da6349
Revises:
Create Date: 2026-10-08 01:53:07.235590
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5735f1da6349"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "courses",
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("semester", sa.String(length=64), nullable=False),
        sa.Column("professor_id", sa.Uuid(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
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
        op.f("ix_session_courses_professor_id"),
        "courses",
        ["professor_id"],
        unique=False,
        schema="session",
    )
    op.create_index(
        op.f("ix_session_courses_semester"), "courses", ["semester"], unique=False, schema="session"
    )
    op.create_table(
        "lecture_sessions",
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("professor_id", sa.Uuid(), nullable=False),
        sa.Column("room", sa.String(length=64), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "CREATED",
                "ACTIVE",
                "FINAL_VERIFICATION",
                "CLOSED",
                name="session_status",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="session",
            ),
            nullable=False,
        ),
        sa.Column("qr_secret", sa.String(length=512), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("final_verification_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attendance_finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('CREATED', 'ACTIVE', 'FINAL_VERIFICATION', 'CLOSED')",
            name=op.f("ck_lecture_sessions_session_status"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["session.courses.id"],
            name=op.f("fk_lecture_sessions_course_id_courses"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lecture_sessions")),
        schema="session",
    )
    op.create_index(
        "ix_lecture_sessions_status_final_expiry",
        "lecture_sessions",
        ["status", "final_verification_expires_at"],
        unique=False,
        schema="session",
    )
    op.create_index(
        op.f("ix_session_lecture_sessions_course_id"),
        "lecture_sessions",
        ["course_id"],
        unique=False,
        schema="session",
    )
    op.create_index(
        op.f("ix_session_lecture_sessions_professor_id"),
        "lecture_sessions",
        ["professor_id"],
        unique=False,
        schema="session",
    )
    op.create_index(
        "uq_lecture_sessions_one_open_per_course",
        "lecture_sessions",
        ["course_id"],
        unique=True,
        schema="session",
        postgresql_where=sa.text("status <> 'CLOSED'"),
    )


def downgrade() -> None:

    op.drop_index(
        "uq_lecture_sessions_one_open_per_course",
        table_name="lecture_sessions",
        schema="session",
        postgresql_where=sa.text("status <> 'CLOSED'"),
    )
    op.drop_index(
        op.f("ix_session_lecture_sessions_professor_id"),
        table_name="lecture_sessions",
        schema="session",
    )
    op.drop_index(
        op.f("ix_session_lecture_sessions_course_id"),
        table_name="lecture_sessions",
        schema="session",
    )
    op.drop_index(
        "ix_lecture_sessions_status_final_expiry", table_name="lecture_sessions", schema="session"
    )
    op.drop_table("lecture_sessions", schema="session")
    op.drop_index(op.f("ix_session_courses_semester"), table_name="courses", schema="session")
    op.drop_index(op.f("ix_session_courses_professor_id"), table_name="courses", schema="session")
    op.drop_table("courses", schema="session")

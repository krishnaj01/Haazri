"""initial attendance schema

Revision ID: 6cb84e129968
Revises:
Create Date: 2026-10-08 01:53:07.933868
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "6cb84e129968"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "attendance",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("lecture_session_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("credential_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "TEMPORARY",
                "CONFIRMED",
                "EXPIRED",
                name="attendance_status",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="attendance",
            ),
            nullable=False,
        ),
        sa.Column("start_token_hash", sa.String(length=64), nullable=False),
        sa.Column("final_token_hash", sa.String(length=64), nullable=True),
        sa.Column("start_scanned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("final_scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("final_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('TEMPORARY', 'CONFIRMED', 'EXPIRED')",
            name=op.f("ck_attendance_attendance_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance")),
        sa.UniqueConstraint(
            "student_id", "lecture_session_id", name="uq_attendance_student_session"
        ),
        schema="attendance",
    )
    op.create_index(
        op.f("ix_attendance_attendance_course_id"),
        "attendance",
        ["course_id"],
        unique=False,
        schema="attendance",
    )
    op.create_index(
        "ix_attendance_session_status",
        "attendance",
        ["lecture_session_id", "status"],
        unique=False,
        schema="attendance",
    )
    op.create_index(
        "ix_attendance_student_started",
        "attendance",
        ["student_id", "started_at"],
        unique=False,
        schema="attendance",
    )
    op.create_table(
        "attendance_events",
        sa.Column("attendance_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column(
            "timestamp", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("challenge_id", sa.String(length=128), nullable=True),
        sa.Column("scanned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["attendance_id"],
            ["attendance.attendance.id"],
            name=op.f("fk_attendance_events_attendance_id_attendance"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attendance_events")),
        schema="attendance",
    )
    op.create_index(
        op.f("ix_attendance_attendance_events_attendance_id"),
        "attendance_events",
        ["attendance_id"],
        unique=False,
        schema="attendance",
    )


def downgrade() -> None:

    op.drop_index(
        op.f("ix_attendance_attendance_events_attendance_id"),
        table_name="attendance_events",
        schema="attendance",
    )
    op.drop_table("attendance_events", schema="attendance")
    op.drop_index("ix_attendance_student_started", table_name="attendance", schema="attendance")
    op.drop_index("ix_attendance_session_status", table_name="attendance", schema="attendance")
    op.drop_index(
        op.f("ix_attendance_attendance_course_id"), table_name="attendance", schema="attendance"
    )
    op.drop_table("attendance", schema="attendance")

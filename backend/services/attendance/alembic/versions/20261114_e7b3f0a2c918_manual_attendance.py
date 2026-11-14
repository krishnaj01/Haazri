"""manual attendance: source + marked_by; scan-only columns nullable

Professors can add a student's attendance by roll number (CONFIRMED directly, no scan, no
device), so the START scan columns are only required for SCAN rows. Approved 2026-11-14.

Revision ID: e7b3f0a2c918
Revises: c4d2a7e9b513
Create Date: 2026-11-14 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7b3f0a2c918"
down_revision: str | None = "c4d2a7e9b513"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCAN_COLUMNS = ("credential_id", "start_token_hash", "start_scanned_at", "start_received_at")


def upgrade() -> None:
    op.add_column(
        "attendance",
        sa.Column("source", sa.String(length=24), nullable=False, server_default="SCAN"),
        schema="attendance",
    )
    op.create_check_constraint(
        op.f("ck_attendance_attendance_source"),
        "attendance",
        "source IN ('SCAN', 'MANUAL')",
        schema="attendance",
    )
    op.add_column(
        "attendance", sa.Column("marked_by", sa.Uuid(), nullable=True), schema="attendance"
    )
    for column in SCAN_COLUMNS:
        op.alter_column("attendance", column, nullable=True, schema="attendance")
    # Every SCAN row still carries its scan evidence.
    op.create_check_constraint(
        op.f("ck_attendance_scan_evidence"),
        "attendance",
        "source <> 'SCAN' OR (credential_id IS NOT NULL AND start_token_hash IS NOT NULL "
        "AND start_scanned_at IS NOT NULL AND start_received_at IS NOT NULL)",
        schema="attendance",
    )


def downgrade() -> None:
    op.execute("DELETE FROM attendance.attendance WHERE source = 'MANUAL'")
    op.drop_constraint(op.f("ck_attendance_scan_evidence"), "attendance", schema="attendance")
    for column in SCAN_COLUMNS:
        op.alter_column("attendance", column, nullable=False, schema="attendance")
    op.drop_column("attendance", "marked_by", schema="attendance")
    op.drop_constraint(op.f("ck_attendance_attendance_source"), "attendance", schema="attendance")
    op.drop_column("attendance", "source", schema="attendance")

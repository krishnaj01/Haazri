"""lecture_sessions.check_in_closes_at (timed check-in QR)

Revision ID: c4a1e9d07b52
Revises: 8e3c8707d106
Create Date: 2026-11-14 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4a1e9d07b52"
down_revision: str | None = "8e3c8707d106"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "lecture_sessions",
        sa.Column("check_in_closes_at", sa.DateTime(timezone=True), nullable=True),
        schema="session",
    )


def downgrade() -> None:
    op.drop_column("lecture_sessions", "check_in_closes_at", schema="session")

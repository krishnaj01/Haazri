"""drop lecture_sessions.room

Revision ID: b81f3c6d2e47
Revises: 5735f1da6349
Create Date: 2026-10-09 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b81f3c6d2e47"
down_revision: str | None = "5735f1da6349"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("lecture_sessions", "room", schema="session")


def downgrade() -> None:
    op.add_column(
        "lecture_sessions",
        sa.Column("room", sa.String(length=64), nullable=True),
        schema="session",
    )

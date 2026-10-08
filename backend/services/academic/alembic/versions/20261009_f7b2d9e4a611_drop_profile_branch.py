"""profiles drop branch — a student's branch is their department

Revision ID: f7b2d9e4a611
Revises: e1a5c3b7d902
Create Date: 2026-10-09 13:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f7b2d9e4a611"
down_revision: str | None = "e1a5c3b7d902"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("profiles", "branch", schema="academic")


def downgrade() -> None:
    op.add_column(
        "profiles", sa.Column("branch", sa.String(length=100), nullable=True), schema="academic"
    )

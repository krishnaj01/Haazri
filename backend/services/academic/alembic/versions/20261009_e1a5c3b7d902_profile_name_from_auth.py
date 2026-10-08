"""profiles no longer store a name — it comes from Google via auth

Revision ID: e1a5c3b7d902
Revises: 5a6972ac2b8a
Create Date: 2026-10-09 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1a5c3b7d902"
down_revision: str | None = "5a6972ac2b8a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("profiles", "name", schema="academic")


def downgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column("name", sa.String(length=200), nullable=False, server_default=""),
        schema="academic",
    )
    op.alter_column("profiles", "name", server_default=None, schema="academic")

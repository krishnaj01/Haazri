"""device change requests are addressed to one reviewer

Revision ID: 7c1e4b2a9d10
Revises: 2d68ef5b329c
Create Date: 2026-10-09 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7c1e4b2a9d10"
down_revision: str | None = "2d68ef5b329c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "device_change_requests",
        sa.Column("reviewer_id", sa.Uuid(), nullable=True),
        schema="auth",
    )
    op.create_foreign_key(
        op.f("fk_device_change_requests_reviewer_id_users"),
        "device_change_requests",
        "users",
        ["reviewer_id"],
        ["id"],
        source_schema="auth",
        referent_schema="auth",
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_auth_device_change_requests_reviewer_id"),
        "device_change_requests",
        ["reviewer_id"],
        unique=False,
        schema="auth",
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_auth_device_change_requests_reviewer_id"),
        table_name="device_change_requests",
        schema="auth",
    )
    op.drop_constraint(
        op.f("fk_device_change_requests_reviewer_id_users"),
        "device_change_requests",
        schema="auth",
        type_="foreignkey",
    )
    op.drop_column("device_change_requests", "reviewer_id", schema="auth")

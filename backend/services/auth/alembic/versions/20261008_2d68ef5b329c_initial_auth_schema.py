"""initial auth schema

Revision ID: 2d68ef5b329c
Revises:
Create Date: 2026-10-08 01:53:06.554027
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "2d68ef5b329c"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:

    op.create_table(
        "users",
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("google_sub", sa.String(length=64), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("avatar_url", sa.String(length=1024), nullable=True),
        sa.Column(
            "role",
            sa.Enum(
                "STUDENT",
                "PROFESSOR",
                "ADMIN",
                name="role",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="auth",
            ),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "ONBOARDING",
                "ACTIVE",
                "PENDING_APPROVAL",
                "REJECTED",
                "SUSPENDED",
                name="status",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="auth",
            ),
            nullable=False,
        ),
        sa.Column("devices_used", sa.Integer(), server_default="0", nullable=False),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_reason", sa.String(length=500), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("role IN ('STUDENT', 'PROFESSOR', 'ADMIN')", name=op.f("ck_users_role")),
        sa.CheckConstraint(
            "status IN ('ONBOARDING', 'ACTIVE', 'PENDING_APPROVAL', 'REJECTED', 'SUSPENDED')",
            name=op.f("ck_users_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("google_sub", name=op.f("uq_users_google_sub")),
        schema="auth",
    )
    op.create_index(op.f("ix_auth_users_email"), "users", ["email"], unique=True, schema="auth")
    op.create_index(op.f("ix_auth_users_status"), "users", ["status"], unique=False, schema="auth")
    op.create_table(
        "device_change_requests",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "APPROVED",
                "REJECTED",
                name="device_request_status",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="auth",
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name=op.f("ck_device_change_requests_device_request_status"),
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["auth.users.id"],
            name=op.f("fk_device_change_requests_student_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_device_change_requests")),
        schema="auth",
    )
    op.create_index(
        op.f("ix_auth_device_change_requests_status"),
        "device_change_requests",
        ["status"],
        unique=False,
        schema="auth",
    )
    op.create_index(
        op.f("ix_auth_device_change_requests_student_id"),
        "device_change_requests",
        ["student_id"],
        unique=False,
        schema="auth",
    )
    op.create_index(
        "uq_device_change_requests_one_pending",
        "device_change_requests",
        ["student_id"],
        unique=True,
        schema="auth",
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.create_table(
        "refresh_tokens",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by", sa.Uuid(), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["auth.users.id"],
            name=op.f("fk_refresh_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
        schema="auth",
    )
    op.create_index(
        op.f("ix_auth_refresh_tokens_family_id"),
        "refresh_tokens",
        ["family_id"],
        unique=False,
        schema="auth",
    )
    op.create_index(
        op.f("ix_auth_refresh_tokens_user_id"),
        "refresh_tokens",
        ["user_id"],
        unique=False,
        schema="auth",
    )
    op.create_table(
        "registration_windows",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("opened_by", sa.Uuid(), nullable=False),
        sa.Column(
            "opened_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["auth.users.id"],
            name=op.f("fk_registration_windows_student_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_registration_windows")),
        schema="auth",
    )
    op.create_index(
        op.f("ix_auth_registration_windows_student_id"),
        "registration_windows",
        ["student_id"],
        unique=False,
        schema="auth",
    )
    op.create_table(
        "webauthn_credentials",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("credential_id", sa.String(length=1024), nullable=False),
        sa.Column("public_key", sa.LargeBinary(), nullable=False),
        sa.Column("aaguid", sa.String(length=64), nullable=True),
        sa.Column("sign_count", sa.Integer(), nullable=False),
        sa.Column("transports", postgresql.ARRAY(sa.String(length=32)), nullable=False),
        sa.Column("device_type", sa.String(length=32), nullable=True),
        sa.Column("backed_up", sa.Boolean(), nullable=False),
        sa.Column("device_label", sa.String(length=120), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "ACTIVE",
                "REVOKED",
                name="credential_status",
                native_enum=False,
                create_constraint=False,
                length=24,
                schema="auth",
            ),
            nullable=False,
        ),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by", sa.Uuid(), nullable=True),
        sa.Column("revocation_reason", sa.String(length=500), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'REVOKED')",
            name=op.f("ck_webauthn_credentials_credential_status"),
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["auth.users.id"],
            name=op.f("fk_webauthn_credentials_student_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_webauthn_credentials")),
        sa.UniqueConstraint("credential_id", name=op.f("uq_webauthn_credentials_credential_id")),
        schema="auth",
    )
    op.create_index(
        "ix_webauthn_credentials_student_registered",
        "webauthn_credentials",
        ["student_id", "registered_at"],
        unique=False,
        schema="auth",
    )
    op.create_index(
        "uq_webauthn_credentials_one_active",
        "webauthn_credentials",
        ["student_id"],
        unique=True,
        schema="auth",
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_table(
        "events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "ts", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("service", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("actor_role", sa.String(length=16), nullable=True),
        sa.Column("entity_type", sa.String(length=32), nullable=True),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("ip", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_events")),
        schema="audit",
    )
    op.create_index(
        "ix_audit_events_actor_id", "events", ["actor_id"], unique=False, schema="audit"
    )
    op.create_index(
        "ix_audit_events_event_type", "events", ["event_type"], unique=False, schema="audit"
    )
    op.create_index(
        "ix_audit_events_session_id", "events", ["session_id"], unique=False, schema="audit"
    )
    op.create_index("ix_audit_events_ts", "events", ["ts"], unique=False, schema="audit")
    # audit.events is append-only for everyone, including its owner.
    op.execute(
        """
        CREATE FUNCTION audit.forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit.events is append-only';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER events_append_only BEFORE UPDATE OR DELETE ON audit.events "
        "FOR EACH ROW EXECUTE FUNCTION audit.forbid_mutation()"
    )
    op.execute(
        "CREATE TRIGGER events_no_truncate BEFORE TRUNCATE ON audit.events "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit.forbid_mutation()"
    )


def downgrade() -> None:

    op.drop_index("ix_audit_events_ts", table_name="events", schema="audit")
    op.drop_index("ix_audit_events_session_id", table_name="events", schema="audit")
    op.drop_index("ix_audit_events_event_type", table_name="events", schema="audit")
    op.drop_index("ix_audit_events_actor_id", table_name="events", schema="audit")
    op.execute("DROP TRIGGER IF EXISTS events_no_truncate ON audit.events")
    op.execute("DROP TRIGGER IF EXISTS events_append_only ON audit.events")
    op.drop_table("events", schema="audit")
    op.execute("DROP FUNCTION IF EXISTS audit.forbid_mutation()")
    op.drop_index(
        "uq_webauthn_credentials_one_active",
        table_name="webauthn_credentials",
        schema="auth",
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.drop_index(
        "ix_webauthn_credentials_student_registered",
        table_name="webauthn_credentials",
        schema="auth",
    )
    op.drop_table("webauthn_credentials", schema="auth")
    op.drop_index(
        op.f("ix_auth_registration_windows_student_id"),
        table_name="registration_windows",
        schema="auth",
    )
    op.drop_table("registration_windows", schema="auth")
    op.drop_index(
        op.f("ix_auth_refresh_tokens_user_id"), table_name="refresh_tokens", schema="auth"
    )
    op.drop_index(
        op.f("ix_auth_refresh_tokens_family_id"), table_name="refresh_tokens", schema="auth"
    )
    op.drop_table("refresh_tokens", schema="auth")
    op.drop_index(
        "uq_device_change_requests_one_pending",
        table_name="device_change_requests",
        schema="auth",
        postgresql_where=sa.text("status = 'PENDING'"),
    )
    op.drop_index(
        op.f("ix_auth_device_change_requests_student_id"),
        table_name="device_change_requests",
        schema="auth",
    )
    op.drop_index(
        op.f("ix_auth_device_change_requests_status"),
        table_name="device_change_requests",
        schema="auth",
    )
    op.drop_table("device_change_requests", schema="auth")
    op.drop_index(op.f("ix_auth_users_status"), table_name="users", schema="auth")
    op.drop_index(op.f("ix_auth_users_email"), table_name="users", schema="auth")
    op.drop_table("users", schema="auth")

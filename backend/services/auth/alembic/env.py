"""Auth owns the `auth` schema and the shared append-only `audit` schema."""

from app.core.config import get_settings
from app.models import Base
from common.alembic_env import run_migrations
from common.audit import AuditBase

run_migrations(
    [Base.metadata, AuditBase.metadata], version_schema="auth", url=get_settings().database_url
)

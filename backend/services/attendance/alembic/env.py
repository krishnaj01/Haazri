from app.core.config import get_settings
from app.models import Base
from common.alembic_env import run_migrations

run_migrations([Base.metadata], version_schema="attendance", url=get_settings().database_url)

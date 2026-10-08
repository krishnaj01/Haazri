from functools import lru_cache

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "academic"

    auth_service_url: str = "http://auth:8000"
    session_service_url: str = "http://session:8000"

    # Bulk imports (JSON or CSV) — validated fully, then committed all-or-nothing.
    import_max_rows: int = 5000
    import_max_bytes: int = 2 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()

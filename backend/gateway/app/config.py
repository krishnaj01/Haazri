from functools import lru_cache
from pathlib import Path

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "gateway"

    auth_service_url: str = "http://auth:8000"
    session_service_url: str = "http://session:8000"
    attendance_service_url: str = "http://attendance:8000"
    academic_service_url: str = "http://academic:8000"
    routes_file: Path = Path(__file__).with_name("routes.yaml")

    upstream_timeout_seconds: float = 15.0
    rate_limit_enabled: bool = True
    hsts: bool = True

    @property
    def upstreams(self) -> dict[str, str]:
        return {
            "auth": self.auth_service_url,
            "session": self.session_service_url,
            "attendance": self.attendance_service_url,
            "academic": self.academic_service_url,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()

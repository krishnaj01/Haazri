from functools import lru_cache

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "attendance"

    auth_service_url: str = "http://auth:8000"
    session_service_url: str = "http://session:8000"
    academic_service_url: str = "http://academic:8000"

    # How long a student has to finish the biometric step after /scan/options.
    challenge_ttl_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()

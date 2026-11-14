from functools import lru_cache

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "attendance"

    auth_service_url: str = "http://auth:8000"
    session_service_url: str = "http://session:8000"
    academic_service_url: str = "http://academic:8000"

    # How long a student has to finish the biometric step after /scan/options.
    challenge_ttl_seconds: int = 60

    # Dashboards: weeks/days are cut in the institute's time zone; below this % is "at risk".
    report_timezone: str = "Asia/Kolkata"
    attendance_threshold: float = 75.0
    # Fewer lectures than this and nobody is called "at risk" yet.
    at_risk_min_lectures: int = 3
    # Missed (absent or left early) this many lectures in a row -> flagged.
    streak_alert: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()

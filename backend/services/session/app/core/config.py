from functools import lru_cache

from pydantic import SecretStr

from common.config import BaseServiceSettings


class Settings(BaseServiceSettings):
    service_name: str = "session"

    academic_service_url: str = "http://academic:8000"
    attendance_service_url: str = "http://attendance:8000"
    frontend_url: str = "https://localhost:5173"

    # Fernet key used to encrypt each session's QR HMAC secret at rest.
    qr_encryption_key: SecretStr = SecretStr("")

    # QR timing (seconds). A QR is valid for its own bucket plus a small grace period.
    qr_rotation_seconds: int = 6
    qr_grace_seconds: int = 2
    # Client-side scan time bounds (anti-forgery), see plan §3.5.
    clock_skew_seconds: int = 5
    max_scan_lag_seconds: int = 30

    # The check-in (START) QR is shown for this long after the lecture starts, then it stops
    # (no QR, no scans) until the professor reopens check-in for another window.
    check_in_window_seconds: int = 600
    final_window_seconds: int = 300
    min_final_window_seconds: int = 30
    max_final_window_seconds: int = 1800

    ws_ticket_ttl_seconds: int = 30
    sweeper_interval_seconds: int = 15
    # Wait this long after CLOSED before expiring TEMPORARY rows, so in-flight final
    # scans (scanned before closed_at, still doing biometrics) can still confirm.
    expiry_grace_seconds: int = 90


@lru_cache
def get_settings() -> Settings:
    return Settings()

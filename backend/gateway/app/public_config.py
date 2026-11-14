"""Values the web client needs, read from the shared tunables file (backend/config/haazri.yaml).

Served at GET /api/v1/config (no auth) so the frontend never hard-codes the threshold, the
streak alert or the window lengths. Defaults match the services' own defaults.
"""

from typing import Any

from common.config import load_config_file
from common.schemas import APIModel


class PublicConfig(APIModel):
    attendance_threshold: float = 75.0
    at_risk_min_lectures: int = 3
    streak_alert: int = 3
    qr_rotation_seconds: int = 6
    check_in_window_seconds: int = 600
    final_window_seconds: int = 300
    min_final_window_seconds: int = 30
    max_final_window_seconds: int = 1800
    report_timezone: str = "Asia/Kolkata"


# Which section of the file each public value comes from.
SOURCES = {
    "attendance_threshold": "attendance",
    "at_risk_min_lectures": "attendance",
    "streak_alert": "attendance",
    "qr_rotation_seconds": "session",
    "check_in_window_seconds": "session",
    "final_window_seconds": "session",
    "min_final_window_seconds": "session",
    "max_final_window_seconds": "session",
    "report_timezone": "shared",
}


def public_config(data: dict[str, Any] | None = None) -> PublicConfig:
    data = load_config_file() if data is None else data
    values = {
        key: (data.get(section) or {})[key]
        for key, section in SOURCES.items()
        if key in (data.get(section) or {})
    }
    return PublicConfig(**values)

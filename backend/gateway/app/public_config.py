"""Values the web client needs, read from the shared tunables file (backend/config/haazri.yaml).

Served at GET /api/v1/config (no auth) so the frontend never hard-codes the institution, the
threshold, the streak alert or the window lengths. Defaults match the services' own defaults.
"""

from typing import Any

from common.config import load_config_file
from common.institution import Institution, ProgramDef
from common.schemas import APIModel


class PublicInstitution(APIModel):
    name: str
    short_name: str
    email_domains: list[str]
    programs: list[ProgramDef]
    # Every term, defaults filled in.
    terms: dict[str, str]
    roll_no_pattern: str | None

    @classmethod
    def of(cls, inst: Institution) -> "PublicInstitution":
        return cls(
            name=inst.name,
            short_name=inst.short_name,
            email_domains=inst.email_domains,
            programs=inst.programs,
            terms=inst.all_terms,
            roll_no_pattern=inst.roll_no_pattern,
        )


class PublicConfig(APIModel):
    institution: PublicInstitution = PublicInstitution.of(Institution())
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


def public_config(
    data: dict[str, Any] | None = None, institution: Institution | None = None
) -> PublicConfig:
    """``institution`` is the gateway's own (env-overridable) setting; without it the file's
    section is used."""
    data = load_config_file() if data is None else data
    if institution is None:
        institution = Institution(**(data.get("institution") or {}))
    values: dict[str, Any] = {
        key: (data.get(section) or {})[key]
        for key, section in SOURCES.items()
        if key in (data.get(section) or {})
    }
    return PublicConfig(institution=PublicInstitution.of(institution), **values)

"""The shared tunables file (backend/config/haazri.yaml) loads into this service's settings."""

from pathlib import Path

from app.core.config import Settings
from common.config import CONFIG_ENV

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "haazri.yaml"


def test_repository_config_file_loads(monkeypatch) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(REPO_FILE))
    settings = Settings()  # unknown keys in this service's section would raise here
    assert settings.report_timezone if hasattr(settings, "report_timezone") else True

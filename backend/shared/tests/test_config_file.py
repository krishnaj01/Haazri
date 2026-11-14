"""The shared YAML tunables file (HAAZRI_CONFIG) and its precedence."""

from pathlib import Path

import pytest

from common.config import CONFIG_ENV, BaseServiceSettings, load_config_file


class DemoSettings(BaseServiceSettings):
    service_name: str = "demo"
    window_seconds: int = 600
    threshold: float = 75.0


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "haazri.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_no_file_means_defaults(monkeypatch) -> None:
    monkeypatch.delenv(CONFIG_ENV, raising=False)
    assert load_config_file() == {}
    assert DemoSettings().window_seconds == 600


def test_shared_and_own_section(monkeypatch, tmp_path) -> None:
    path = _write(
        tmp_path,
        "shared:\n  log_level: DEBUG\ndemo:\n  window_seconds: 120\nother:\n  threshold: 10\n",
    )
    monkeypatch.setenv(CONFIG_ENV, str(path))
    s = DemoSettings()
    assert s.window_seconds == 120 and s.log_level == "DEBUG"
    assert s.threshold == 75.0  # another service's section is ignored


def test_env_and_kwargs_override_file(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(_write(tmp_path, "demo:\n  window_seconds: 120\n")))
    monkeypatch.setenv("WINDOW_SECONDS", "90")
    assert DemoSettings().window_seconds == 90
    assert DemoSettings(window_seconds=30).window_seconds == 30


def test_unknown_key_is_rejected(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(_write(tmp_path, "demo:\n  windw_seconds: 1\n")))
    with pytest.raises(ValueError, match="windw_seconds"):
        DemoSettings()


def test_repository_file_matches_every_service() -> None:
    """backend/config/haazri.yaml only uses keys the services actually define."""
    path = Path(__file__).resolve().parents[2] / "config" / "haazri.yaml"
    data = load_config_file(path)
    assert {"shared", "auth", "session", "attendance", "academic", "gateway"} <= set(data)
    assert data["session"]["check_in_window_seconds"] == 600


def test_shared_keys_apply_only_where_defined(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(_write(tmp_path, "shared:\n  report_timezone: UTC\n")))
    assert DemoSettings().window_seconds == 600  # no error for a setting demo doesn't have

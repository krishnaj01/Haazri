"""GET /api/v1/config: the client-facing tunables from the shared YAML file."""

from pathlib import Path

from app.public_config import public_config
from common.config import CONFIG_ENV, load_config_file

REPO_FILE = Path(__file__).resolve().parents[2] / "config" / "haazri.yaml"


async def test_served_without_auth(client) -> None:
    resp = await client.get("/api/v1/config")
    assert resp.status_code == 200
    body = resp.json()
    assert body["attendance_threshold"] == 75.0 and body["check_in_window_seconds"] == 600
    assert body["streak_alert"] == 3 and "public" in resp.headers["cache-control"]


def test_values_come_from_their_sections() -> None:
    cfg = public_config(
        {
            "attendance": {"attendance_threshold": 80, "streak_alert": 4},
            "session": {"check_in_window_seconds": 300, "qr_rotation_seconds": 5},
            "shared": {"report_timezone": "UTC"},
            "gateway": {"attendance_threshold": 1},  # wrong section: ignored
        }
    )
    assert cfg.attendance_threshold == 80 and cfg.streak_alert == 4
    assert cfg.check_in_window_seconds == 300 and cfg.qr_rotation_seconds == 5
    assert cfg.report_timezone == "UTC" and cfg.final_window_seconds == 300


def test_institution_is_public() -> None:
    cfg = public_config(
        {"institution": {"name": "Example College", "email_domains": ["example.edu"]}}
    )
    inst = cfg.institution
    assert inst.name == "Example College" and inst.email_domains == ["example.edu"]
    assert inst.terms["roll_no"] == "Roll number" and inst.programs[0].code == "BTECH"


async def test_served_institution(client) -> None:
    body = (await client.get("/api/v1/config")).json()
    assert set(body["institution"]) == {
        "name",
        "short_name",
        "email_domains",
        "programs",
        "terms",
        "roll_no_pattern",
    }


def test_repository_file(monkeypatch) -> None:
    monkeypatch.setenv(CONFIG_ENV, str(REPO_FILE))
    assert public_config().check_in_window_seconds == 600
    assert public_config().institution.email_domains == ["iitbhilai.ac.in"]
    assert load_config_file()["gateway"]["rate_limit_enabled"] is True

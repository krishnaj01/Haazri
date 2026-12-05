"""Behaviour that follows the `institution` config: programs, roll-number format, templates."""

import pytest

from common.institution import Institution, ProgramDef
from common.security.rbac import Role
from tests.api.test_imports import errors_of, upload

BASE = "/api/v1/academic"


@pytest.fixture
def college(settings, monkeypatch) -> Institution:
    inst = Institution(
        email_domains=["college.edu"],
        programs=[ProgramDef(code="BA", label="B.A."), ProgramDef(code="MBA", label="MBA")],
        roll_no_pattern=r"^[0-9]{6}$",
    )
    monkeypatch.setattr(settings, "institution", inst)
    return inst


class TestProfileRules:
    async def test_program_must_be_configured(self, client, world, college) -> None:
        sid, _ = world.user(Role.STUDENT)
        bad = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"program": "BTECH"}
        )
        assert bad.status_code == 400 and bad.json()["error"]["code"] == "invalid_program"
        ok = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"program": "mba"}
        )
        assert ok.status_code == 200 and ok.json()["program"] == "MBA"

    async def test_roll_no_must_match_pattern(self, client, world, college) -> None:
        sid, _ = world.user(Role.STUDENT)
        bad = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"roll_no": "AB12"}
        )
        assert bad.status_code == 400 and bad.json()["error"]["code"] == "invalid_roll_no"
        ok = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"roll_no": "123456"}
        )
        assert ok.status_code == 200

    async def test_default_institution_accepts_any_roll_no(self, client, world) -> None:
        sid, _ = world.user(Role.STUDENT)
        resp = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"roll_no": "X-1"}
        )
        assert resp.status_code == 200


class TestImports:
    async def test_student_rows_follow_the_config(self, client, world, college) -> None:
        await world.department("CSE")
        text = (
            "email,roll_no,department_code,program,batch_year\n"
            "a@iitbhilai.ac.in,123456,CSE,BA,2024\n"
            "b@iitbhilai.ac.in,1234,CSE,BTECH,2024\n"
        )
        errs = errors_of(await upload(client, world.admin, "students", text, dry_run=True))
        assert (2, "program", "Unknown program; use BA, MBA") in errs
        assert (2, "roll_no", "Does not match the institute's roll no format") in errs
        assert not [e for e in errs if e[0] == 1]

    async def test_templates_use_the_institution(self, client, world, college) -> None:
        kinds = (await client.get(f"{BASE}/imports", headers=world.admin)).json()
        students = next(k for k in kinds if k["kind"] == "students")
        cols = {c["name"]: c for c in students["columns"]}
        assert cols["email"]["example"] == "rahul@college.edu"
        assert (
            cols["program"]["description"] == "One of BA, MBA"
            and cols["program"]["example"] == "BA"
        )
        csv = (await client.get(f"{BASE}/imports/students/template", headers=world.admin)).text
        assert "rahul@college.edu" in csv and "@iitbhilai" not in csv

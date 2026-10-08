import pytest
from sqlalchemy import select

from common.audit import AuditEvent
from common.security.rbac import Role

BASE = "/api/v1/academic"


class TestDepartments:
    async def test_crud(self, client, world, db) -> None:
        dept = await world.department("cse")
        assert dept["code"] == "CSE"
        resp = await client.patch(
            f"{BASE}/departments/{dept['id']}", headers=world.admin, json={"name": "Computing"}
        )
        assert resp.json()["name"] == "Computing"
        listed = (
            await client.get(f"{BASE}/departments", headers=world.admin, params={"q": "comp"})
        ).json()
        assert listed["total"] == 1
        assert (
            await client.delete(f"{BASE}/departments/{dept['id']}", headers=world.admin)
        ).status_code == 204
        events = set((await db.scalars(select(AuditEvent.event_type))).all())
        assert {"DEPARTMENT_CREATED", "DEPARTMENT_UPDATED", "DEPARTMENT_DELETED"} <= events

    async def test_duplicate_code(self, client, world) -> None:
        await world.department("EE")
        resp = await client.post(
            f"{BASE}/departments", headers=world.admin, json={"code": "ee", "name": "x"}
        )
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "department_code_taken"

    async def test_in_use_cannot_be_deleted(self, client, world) -> None:
        dept = await world.department()
        await world.course("CS101", dept["id"])
        resp = await client.delete(f"{BASE}/departments/{dept['id']}", headers=world.admin)
        assert resp.json()["error"]["code"] == "department_in_use"

    @pytest.mark.parametrize("code", ["", "C", "a b!", "x" * 17])
    async def test_code_validation(self, client, world, code) -> None:
        resp = await client.post(
            f"{BASE}/departments", headers=world.admin, json={"code": code, "name": "x"}
        )
        assert resp.status_code == 422


class TestSemesters:
    async def test_only_one_current(self, client, world) -> None:
        a = await world.semester("2026-MONSOON", current=True)
        b = await world.semester("2027-SPRING", current=True)
        rows = (await client.get(f"{BASE}/semesters", headers=world.admin)).json()["items"]
        current = {r["code"]: r["is_current"] for r in rows}
        assert current == {"2026-MONSOON": False, "2027-SPRING": True}
        resp = await client.post(f"{BASE}/semesters/{a['id']}/make-current", headers=world.admin)
        assert resp.json()["is_current"] is True
        b_now = next(
            r
            for r in (await client.get(f"{BASE}/semesters", headers=world.admin)).json()["items"]
            if r["id"] == b["id"]
        )
        assert b_now["is_current"] is False

    async def test_dates_validated(self, client, world) -> None:
        body = {"code": "S1", "name": "S", "start_date": "2026-08-01", "end_date": "2026-07-01"}
        assert (
            await client.post(f"{BASE}/semesters", headers=world.admin, json=body)
        ).status_code == 422
        sem = await world.semester("S2")
        resp = await client.patch(
            f"{BASE}/semesters/{sem['id']}", headers=world.admin, json={"end_date": "2026-01-01"}
        )
        assert resp.json()["error"]["code"] == "invalid_dates"

    async def test_with_offerings_cannot_be_deleted(self, client, world) -> None:
        off = await world.offering()
        resp = await client.delete(f"{BASE}/semesters/{off['semester']['id']}", headers=world.admin)
        assert resp.json()["error"]["code"] == "semester_in_use"

    async def test_delete_unused(self, client, world) -> None:
        sem = await world.semester("S9", current=False)
        assert (
            await client.delete(f"{BASE}/semesters/{sem['id']}", headers=world.admin)
        ).status_code == 204


class TestCatalog:
    async def test_create_update_and_filters(self, client, world) -> None:
        dept = await world.department()
        course = await world.course("cs-301", dept["id"])
        assert course["code"] == "CS-301" and course["department"]["code"] == "CSE"
        resp = await client.patch(
            f"{BASE}/courses/{course['id']}",
            headers=world.admin,
            json={"credits": 4, "is_active": False, "department_id": None},
        )
        body = resp.json()
        assert body["credits"] == 4 and body["is_active"] is False and body["department"] is None
        listed = await client.get(f"{BASE}/courses", headers=world.admin, params={"active": False})
        assert listed.json()["total"] == 1

    async def test_unknown_department(self, client, world) -> None:
        resp = await client.post(
            f"{BASE}/courses",
            headers=world.admin,
            json={
                "code": "X1",
                "name": "X",
                "department_id": "00000000-0000-0000-0000-000000000000",
            },
        )
        assert resp.json()["error"]["code"] == "invalid_department"

    async def test_same_course_many_semesters(self, client, world) -> None:
        prof, _ = world.user(Role.PROFESSOR)
        course = await world.course("CS500")
        for code in ("S1", "S2"):
            sem = await world.semester(code, current=False)
            await world.post(
                "/offerings",
                {"course_id": course["id"], "semester_id": sem["id"], "professor_ids": [str(prof)]},
            )
        got = (await client.get(f"{BASE}/courses/{course['id']}", headers=world.admin)).json()
        assert got["offerings_count"] == 2
        resp = await client.delete(f"{BASE}/courses/{course['id']}", headers=world.admin)
        assert resp.json()["error"]["code"] == "course_has_offerings"

    async def test_students_can_read_catalog(self, client, world) -> None:
        await world.course("CS1")
        _, headers = world.user(Role.STUDENT)
        assert (await client.get(f"{BASE}/courses", headers=headers)).json()["total"] == 1

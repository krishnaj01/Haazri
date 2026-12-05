import uuid

import pytest
from sqlalchemy import select

from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus

BASE = "/api/v1/academic/offerings"


class TestCreate:
    async def test_multiple_professors_and_primary(self, client, world) -> None:
        p1, _ = world.user(Role.PROFESSOR)
        p2, _ = world.user(Role.PROFESSOR)
        course = await world.course()
        sem = await world.semester()
        off = await world.post(
            "/offerings",
            {
                "course_id": course["id"],
                "semester_id": sem["id"],
                "professor_ids": [str(p1), str(p2)],
                "primary_professor_id": str(p2),
            },
        )
        assert [(p["id"], p["is_primary"]) for p in off["professors"]] == [
            (str(p2), True),
            (str(p1), False),
        ]
        assert off["course"]["code"] == "CS301" and off["semester"]["is_current"] is True

    async def test_duplicate_pair(self, client, world) -> None:
        off = await world.offering()
        resp = await client.post(
            BASE,
            headers=world.admin,
            json={
                "course_id": off["course"]["id"],
                "semester_id": off["semester"]["id"],
                "professor_ids": [off["professors"][0]["id"]],
            },
        )
        assert resp.json()["error"]["code"] == "offering_exists"

    async def test_invalid_professor(self, client, world) -> None:
        course = await world.course()
        sem = await world.semester()
        student, _ = world.user(Role.STUDENT)
        pending, _ = world.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        for pid in (student, pending, uuid.uuid4()):
            resp = await client.post(
                BASE,
                headers=world.admin,
                json={
                    "course_id": course["id"],
                    "semester_id": sem["id"],
                    "professor_ids": [str(pid)],
                },
            )
            assert resp.json()["error"]["code"] == "invalid_professor"

    async def test_primary_must_be_listed(self, client, world) -> None:
        p1, _ = world.user(Role.PROFESSOR)
        resp = await client.post(
            BASE,
            headers=world.admin,
            json={
                "course_id": str(uuid.uuid4()),
                "semester_id": str(uuid.uuid4()),
                "professor_ids": [str(p1)],
                "primary_professor_id": str(uuid.uuid4()),
            },
        )
        assert resp.status_code == 422

    async def test_inactive_course(self, client, world) -> None:
        course = await world.course()
        await client.patch(
            f"/api/v1/academic/courses/{course['id']}",
            headers=world.admin,
            json={"is_active": False},
        )
        sem = await world.semester()
        p, _ = world.user(Role.PROFESSOR)
        resp = await client.post(
            BASE,
            headers=world.admin,
            json={"course_id": course["id"], "semester_id": sem["id"], "professor_ids": [str(p)]},
        )
        assert resp.json()["error"]["code"] == "course_inactive"


class TestProfessorsAndVisibility:
    async def test_set_professors(self, client, world, db) -> None:
        off = await world.offering()
        p2, _ = world.user(Role.PROFESSOR)
        resp = await client.put(
            f"{BASE}/{off['id']}/professors",
            headers=world.admin,
            json={"professor_ids": [str(p2)]},
        )
        assert [p["id"] for p in resp.json()["professors"]] == [str(p2)]
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert "OFFERING_PROFESSORS_SET" in events

    async def test_professor_sees_only_own(self, client, world) -> None:
        p1, h1 = world.user(Role.PROFESSOR)
        p2, _ = world.user(Role.PROFESSOR)
        mine = await world.offering([p1], code="CS1", sem_code="S1")
        other = await world.offering([p2], code="CS2", sem_code="S2")
        page = (await client.get(BASE, headers=h1)).json()
        assert [o["id"] for o in page["items"]] == [mine["id"]]
        # The professor_id filter cannot widen a professor's view.
        page = (await client.get(BASE, headers=h1, params={"professor_id": str(p2)})).json()
        assert [o["id"] for o in page["items"]] == [mine["id"]]
        assert (await client.get(f"{BASE}/{other['id']}", headers=h1)).status_code == 404

    async def test_co_professor_sees_it(self, client, world) -> None:
        p1, _ = world.user(Role.PROFESSOR)
        p2, h2 = world.user(Role.PROFESSOR)
        off = await world.offering([p1, p2])
        assert (await client.get(f"{BASE}/{off['id']}", headers=h2)).status_code == 200

    async def test_student_sees_only_enrolled(self, client, world) -> None:
        sid, sh = world.user(Role.STUDENT)
        a = await world.offering(code="CS1", sem_code="S1")
        b = await world.offering(code="CS2", sem_code="S2")
        await world.post(f"/offerings/{a['id']}/enrollments", {"student_ids": [str(sid)]})
        page = (await client.get(BASE, headers=sh)).json()
        assert [o["id"] for o in page["items"]] == [a["id"]]
        assert (await client.get(f"{BASE}/{b['id']}", headers=sh)).status_code == 404

    async def test_current_filter(self, client, world) -> None:
        old = await world.offering(code="CS1", sem_code="OLD")
        course = await world.course("CS9")
        cur = await world.semester("NOW", current=True)
        new = await world.post(
            "/offerings",
            {
                "course_id": course["id"],
                "semester_id": cur["id"],
                "professor_ids": [old["professors"][0]["id"]],
            },
        )
        page = (await client.get(BASE, headers=world.admin, params={"current": True})).json()
        assert [o["id"] for o in page["items"]] == [new["id"]]

    async def test_deactivate_and_delete(self, client, world, fake_sessions) -> None:
        off = await world.offering()
        resp = await client.patch(
            f"{BASE}/{off['id']}", headers=world.admin, json={"is_active": False}
        )
        assert resp.json()["is_active"] is False
        fake_sessions.lectures[uuid.UUID(off["id"])] = 3
        resp = await client.delete(f"{BASE}/{off['id']}", headers=world.admin)
        assert resp.json()["error"]["code"] == "offering_has_lectures"
        fake_sessions.lectures.clear()
        assert (await client.delete(f"{BASE}/{off['id']}", headers=world.admin)).status_code == 204


class TestEnrollments:
    async def test_enroll_list_unenroll(self, client, world, db) -> None:
        prof, ph = world.user(Role.PROFESSOR)
        off = await world.offering([prof])
        s1, _ = world.user(Role.STUDENT)
        s2, _ = world.user(Role.STUDENT)
        res = await world.post(
            f"/offerings/{off['id']}/enrollments", {"student_ids": [str(s1), str(s2), str(s1)]}
        )
        assert res == {"added": 2, "already_enrolled": 0}
        again = await world.post(f"/offerings/{off['id']}/enrollments", {"student_ids": [str(s1)]})
        assert again == {"added": 0, "already_enrolled": 1}

        roster = (await client.get(f"{BASE}/{off['id']}/enrollments", headers=ph)).json()
        assert roster["total"] == 2 and roster["items"][0]["source"] == "MANUAL"
        assert (await client.get(f"{BASE}/{off['id']}", headers=ph)).json()["enrolled_count"] == 2

        resp = await client.delete(f"{BASE}/{off['id']}/enrollments/{s1}", headers=world.admin)
        assert resp.status_code == 204
        resp = await client.delete(f"{BASE}/{off['id']}/enrollments/{s1}", headers=world.admin)
        assert resp.json()["error"]["code"] == "enrollment_not_found"
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert {"ENROLLMENT_ADDED", "ENROLLMENT_REMOVED"} <= set(events)

    async def test_only_students(self, client, world) -> None:
        off = await world.offering()
        prof, _ = world.user(Role.PROFESSOR)
        resp = await client.post(
            f"{BASE}/{off['id']}/enrollments",
            headers=world.admin,
            json={"student_ids": [str(prof)]},
        )
        assert resp.json()["error"]["code"] == "invalid_student"

    async def test_other_professor_cannot_read_roster(self, client, world) -> None:
        off = await world.offering()
        _, other = world.user(Role.PROFESSOR)
        assert (
            await client.get(f"{BASE}/{off['id']}/enrollments", headers=other)
        ).status_code == 404

    async def test_professor_cannot_enroll(self, client, world) -> None:
        prof, ph = world.user(Role.PROFESSOR)
        off = await world.offering([prof])
        s, _ = world.user(Role.STUDENT)
        resp = await client.post(
            f"{BASE}/{off['id']}/enrollments", headers=ph, json={"student_ids": [str(s)]}
        )
        assert resp.status_code == 403


class TestThreshold:
    async def test_create_update_clear(self, client, world, internal) -> None:
        course, sem = await world.course(), await world.semester()
        p, _ = world.user(Role.PROFESSOR)
        made = await client.post(
            BASE,
            headers=world.admin,
            json={
                "course_id": course["id"],
                "semester_id": sem["id"],
                "professor_ids": [str(p)],
                "attendance_threshold": 80,
            },
        )
        assert made.status_code == 201 and made.json()["attendance_threshold"] == 80
        oid = made.json()["id"]
        upd = await client.patch(
            f"{BASE}/{oid}", headers=world.admin, json={"attendance_threshold": 62.5}
        )
        assert upd.json()["attendance_threshold"] == 62.5
        keep = await client.patch(f"{BASE}/{oid}", headers=world.admin, json={"is_active": True})
        assert keep.json()["attendance_threshold"] == 62.5
        brief = (await client.get(f"/internal/offerings/{oid}", headers=internal)).json()
        assert brief["attendance_threshold"] == 62.5
        cleared = await client.patch(
            f"{BASE}/{oid}", headers=world.admin, json={"attendance_threshold": None}
        )
        assert cleared.json()["attendance_threshold"] is None

    @pytest.mark.parametrize("value", [0, -5, 100.5])
    async def test_out_of_range(self, client, world, value) -> None:
        off = await world.offering()
        resp = await client.patch(
            f"{BASE}/{off['id']}", headers=world.admin, json={"attendance_threshold": value}
        )
        assert resp.status_code == 422

    async def test_professor_cannot_set_it(self, client, world) -> None:
        p, headers = world.user(Role.PROFESSOR)
        off = await world.offering([p])
        resp = await client.patch(
            f"{BASE}/{off['id']}", headers=headers, json={"attendance_threshold": 50}
        )
        assert resp.status_code == 403

import uuid

import pytest
from sqlalchemy import select

from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus

COURSES = "/api/v1/courses"


def payload(prof_id: uuid.UUID, code: str = "cs-301") -> dict[str, str]:
    return {
        "code": code,
        "name": "Distributed Systems",
        "semester": "2026-ODD",
        "professor_id": str(prof_id),
    }


class TestCreate:
    async def test_admin_creates_course(self, client, world, db) -> None:
        _, admin = world.admin()
        prof, _ = world.professor()
        resp = await client.post(COURSES, headers=admin, json=payload(prof))
        assert resp.status_code == 201
        body = resp.json()
        assert body["code"] == "CS-301" and body["is_active"] is True
        assert body["professor"]["id"] == str(prof)
        assert (await db.scalars(select(AuditEvent.event_type))).all() == ["COURSE_CREATED"]

    async def test_duplicate_code(self, client, world) -> None:
        _, admin = world.admin()
        prof, _ = world.professor()
        await client.post(COURSES, headers=admin, json=payload(prof))
        dup = await client.post(COURSES, headers=admin, json=payload(prof, "CS-301"))
        assert dup.status_code == 409 and dup.json()["error"]["code"] == "course_code_taken"

    @pytest.mark.parametrize(
        ("role", "status"),
        [
            (Role.STUDENT, UserStatus.ACTIVE),
            (Role.PROFESSOR, UserStatus.PENDING_APPROVAL),
            (Role.ADMIN, UserStatus.ACTIVE),
        ],
    )
    async def test_assignee_must_be_active_professor(self, client, world, role, status) -> None:
        _, admin = world.admin()
        uid, _ = world.user(role, status)
        resp = await client.post(COURSES, headers=admin, json=payload(uid))
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "invalid_professor"

    async def test_unknown_professor(self, client, world) -> None:
        _, admin = world.admin()
        resp = await client.post(COURSES, headers=admin, json=payload(uuid.uuid4()))
        assert resp.json()["error"]["code"] == "invalid_professor"

    @pytest.mark.parametrize(
        "bad", [{"code": "x"}, {"code": "bad code!"}, {"semester": ""}, {"name": ""}]
    )
    async def test_validation(self, client, world, bad) -> None:
        _, admin = world.admin()
        prof, _ = world.professor()
        assert (
            await client.post(COURSES, headers=admin, json=payload(prof) | bad)
        ).status_code == 422

    @pytest.mark.parametrize("role", [Role.PROFESSOR, Role.STUDENT])
    async def test_only_admin_creates(self, client, world, role) -> None:
        prof, _ = world.professor()
        _, headers = world.user(role)
        assert (await client.post(COURSES, headers=headers, json=payload(prof))).status_code == 403


class TestRead:
    async def test_role_scoping(self, client, world) -> None:
        p1, h1 = world.professor()
        p2, _ = world.professor()
        await world.course(p1, code="A1")
        await world.course(p2, code="B1")
        await world.course(p1, code="C1", active=False)
        _, admin = world.admin()
        _, student = world.student()

        assert (await client.get(COURSES, headers=admin)).json()["total"] == 3
        assert {c["code"] for c in (await client.get(COURSES, headers=h1)).json()["items"]} == {
            "A1",
            "C1",
        }
        # A professor cannot widen scope by passing someone else's id.
        spoof = await client.get(COURSES, headers=h1, params={"professor_id": str(p2)})
        assert {c["code"] for c in spoof.json()["items"]} == {"A1", "C1"}
        assert {
            c["code"] for c in (await client.get(COURSES, headers=student)).json()["items"]
        } == {"A1", "B1"}

    async def test_filters(self, client, world) -> None:
        p, _ = world.professor()
        await world.course(p, code="ML101")
        await world.course(p, code="OS202")
        _, admin = world.admin()
        assert (await client.get(COURSES, headers=admin, params={"q": "ml"})).json()["total"] == 1
        assert (await client.get(COURSES, headers=admin, params={"semester": "nope"})).json()[
            "total"
        ] == 0
        assert (await client.get(COURSES, headers=admin, params={"active": False})).json()[
            "total"
        ] == 0

    async def test_get_visibility(self, client, world) -> None:
        p1, h1 = world.professor()
        _p2, h2 = world.professor()
        course = await world.course(p1)
        hidden = await world.course(p1, active=False)
        _, student = world.student()
        assert (await client.get(f"{COURSES}/{course.id}", headers=h1)).status_code == 200
        assert (await client.get(f"{COURSES}/{course.id}", headers=h2)).status_code == 404
        assert (await client.get(f"{COURSES}/{course.id}", headers=student)).status_code == 200
        assert (await client.get(f"{COURSES}/{hidden.id}", headers=student)).status_code == 404
        assert (await client.get(f"{COURSES}/{uuid.uuid4()}", headers=h1)).status_code == 404


class TestUpdateDelete:
    async def test_update_and_reassign(self, client, world) -> None:
        p1, _ = world.professor()
        p2, _ = world.professor()
        course = await world.course(p1)
        _, admin = world.admin()
        resp = await client.patch(
            f"{COURSES}/{course.id}",
            headers=admin,
            json={"name": "Advanced DS", "professor_id": str(p2), "is_active": False},
        )
        body = resp.json()
        assert (
            body["name"] == "Advanced DS"
            and body["professor_id"] == str(p2)
            and not body["is_active"]
        )

    async def test_reassign_to_non_professor(self, client, world) -> None:
        p1, _ = world.professor()
        s, _ = world.student()
        course = await world.course(p1)
        _, admin = world.admin()
        resp = await client.patch(
            f"{COURSES}/{course.id}", headers=admin, json={"professor_id": str(s)}
        )
        assert resp.json()["error"]["code"] == "invalid_professor"

    async def test_professor_cannot_update(self, client, world) -> None:
        p1, h1 = world.professor()
        course = await world.course(p1)
        assert (
            await client.patch(f"{COURSES}/{course.id}", headers=h1, json={"name": "Mine"})
        ).status_code == 403

    async def test_delete_unused_course(self, client, world) -> None:
        p1, _ = world.professor()
        course = await world.course(p1)
        _, admin = world.admin()
        assert (await client.delete(f"{COURSES}/{course.id}", headers=admin)).status_code == 204
        assert (await client.get(f"{COURSES}/{course.id}", headers=admin)).status_code == 404

    async def test_delete_with_history_blocked(self, client, world) -> None:
        p1, h1 = world.professor()
        course = await world.course(p1)
        await client.post("/api/v1/sessions", headers=h1, json={"course_id": str(course.id)})
        _, admin = world.admin()
        resp = await client.delete(f"{COURSES}/{course.id}", headers=admin)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "course_has_sessions"

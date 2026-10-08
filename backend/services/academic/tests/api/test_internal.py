import uuid

from common.security.rbac import Role


class TestInternal:
    async def test_guarded(self, client, world) -> None:
        off = await world.offering()
        assert (await client.get(f"/internal/offerings/{off['id']}")).status_code == 403
        resp = await client.get(f"/internal/offerings/{off['id']}", headers=world.admin)
        assert resp.status_code == 403

    async def test_brief_and_lookup(self, client, world, internal) -> None:
        p1, _ = world.user(Role.PROFESSOR)
        off = await world.offering([p1])
        brief = (await client.get(f"/internal/offerings/{off['id']}", headers=internal)).json()
        assert brief == {
            "id": off["id"],
            "course_code": "CS301",
            "course_name": "Course CS301",
            "semester_code": "S1",
            "semester_name": "S1",
            "is_active": True,
            "professor_ids": [str(p1)],
            "primary_professor_id": str(p1),
        }
        many = await client.post(
            "/internal/offerings/lookup",
            headers=internal,
            json={"ids": [off["id"], str(uuid.uuid4())]},
        )
        assert [b["id"] for b in many.json()] == [off["id"]]
        missing = await client.get(f"/internal/offerings/{uuid.uuid4()}", headers=internal)
        assert missing.status_code == 404

    async def test_inactive_course_makes_offering_inactive(self, client, world, internal) -> None:
        off = await world.offering()
        await client.patch(
            f"/api/v1/academic/courses/{off['course']['id']}",
            headers=world.admin,
            json={"is_active": False},
        )
        brief = (await client.get(f"/internal/offerings/{off['id']}", headers=internal)).json()
        assert brief["is_active"] is False

    async def test_enrollment_queries(self, client, world, internal) -> None:
        sid, _ = world.user(Role.STUDENT)
        off = await world.offering()
        check = {"offering_id": off["id"], "student_id": str(sid)}
        resp = await client.post("/internal/enrollments/check", headers=internal, json=check)
        assert resp.json() == {"enrolled": False}
        await world.post(f"/offerings/{off['id']}/enrollments", {"student_ids": [str(sid)]})
        resp = await client.post("/internal/enrollments/check", headers=internal, json=check)
        assert resp.json() == {"enrolled": True}
        mine = await client.get(f"/internal/students/{sid}/offerings", headers=internal)
        assert mine.json() == {"offering_ids": [off["id"]]}
        roster = await client.get(f"/internal/offerings/{off['id']}/roster", headers=internal)
        assert roster.json() == {"student_ids": [str(sid)]}

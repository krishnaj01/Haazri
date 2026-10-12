from common.security.rbac import Role

BASE = "/api/v1/academic"


class TestProfiles:
    async def test_student_profile_upsert_and_filters(self, client, world) -> None:
        dept = await world.department()
        sid, _ = world.user(Role.STUDENT)
        resp = await client.put(
            f"{BASE}/profiles/{sid}",
            headers=world.admin,
            json={
                "department_id": dept["id"],
                "roll_no": "12340001",
                "program": "BTECH",
                "batch_year": 2024,
            },
        )
        assert resp.status_code == 200 and resp.json()["department"]["code"] == "CSE"
        page = (
            await client.get(
                f"{BASE}/profiles",
                headers=world.admin,
                params={"program": "BTECH", "batch_year": 2024, "q": "1234"},
            )
        ).json()
        assert page["total"] == 1
        assert (await client.get(f"{BASE}/profiles/{sid}", headers=world.admin)).json()[
            "roll_no"
        ] == "12340001"

    async def test_role_specific_fields(self, client, world) -> None:
        pid, _ = world.user(Role.PROFESSOR)
        sid, _ = world.user(Role.STUDENT)
        resp = await client.put(
            f"{BASE}/profiles/{pid}", headers=world.admin, json={"program": "PHD"}
        )
        assert resp.json()["error"]["code"] == "student_fields_for_professor"
        resp = await client.put(
            f"{BASE}/profiles/{sid}", headers=world.admin, json={"designation": "x"}
        )
        assert resp.json()["error"]["code"] == "professor_field"
        resp = await client.put(f"{BASE}/profiles/{world.admin_id}", headers=world.admin, json={})
        assert resp.json()["error"]["code"] == "invalid_profile_user"

    async def test_roll_no_unique(self, client, world) -> None:
        a, _ = world.user(Role.STUDENT)
        b, _ = world.user(Role.STUDENT)
        await client.put(f"{BASE}/profiles/{a}", headers=world.admin, json={"roll_no": "R1"})
        resp = await client.put(f"{BASE}/profiles/{b}", headers=world.admin, json={"roll_no": "R1"})
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "roll_no_taken"

    async def test_missing_profile(self, client, world) -> None:
        sid, _ = world.user(Role.STUDENT)
        resp = await client.get(f"{BASE}/profiles/{sid}", headers=world.admin)
        assert resp.status_code == 404


class TestMe:
    async def test_student_sees_own_enrollments(self, client, world) -> None:
        sid, sh = world.user(Role.STUDENT)
        off = await world.offering()
        await world.offering(code="CS2", sem_code="S2")
        await world.post(f"/offerings/{off['id']}/enrollments", {"student_ids": [str(sid)]})
        me = (await client.get(f"{BASE}/me", headers=sh)).json()
        assert me["profile"] is None and [o["id"] for o in me["offerings"]] == [off["id"]]

    async def test_professor_sees_teaching(self, client, world) -> None:
        pid, ph = world.user(Role.PROFESSOR)
        off = await world.offering([pid])
        me = (await client.get(f"{BASE}/me", headers=ph)).json()
        assert [o["id"] for o in me["offerings"]] == [off["id"]]

    async def test_admin_has_no_offerings(self, client, world) -> None:
        await world.offering()
        assert (await client.get(f"{BASE}/me", headers=world.admin)).json()["offerings"] == []


class TestAvatars:
    """Photos come from auth (Google) on every read — none are stored in academic."""

    async def test_profiles_rosters_and_professors_carry_avatar(
        self, client, world, fake_auth
    ) -> None:
        prof, ph = world.user(Role.PROFESSOR)
        sid, _ = world.user(Role.STUDENT)
        fake_auth.users[prof]["avatar_url"] = "https://lh3.example/prof.jpg"
        fake_auth.users[sid]["avatar_url"] = "https://lh3.example/student.jpg"
        off = await world.offering([prof])
        await world.post(f"/offerings/{off['id']}/enrollments", {"student_ids": [str(sid)]})
        await client.put(f"{BASE}/profiles/{sid}", headers=world.admin, json={"roll_no": "R9"})

        offering = (await client.get(f"{BASE}/offerings/{off['id']}", headers=ph)).json()
        assert offering["professors"][0]["avatar_url"] == "https://lh3.example/prof.jpg"
        roster = (await client.get(f"{BASE}/offerings/{off['id']}/enrollments", headers=ph)).json()
        assert roster["items"][0]["avatar_url"] == "https://lh3.example/student.jpg"
        profile = (await client.get(f"{BASE}/profiles/{sid}", headers=world.admin)).json()
        assert profile["avatar_url"] == "https://lh3.example/student.jpg"

        # A new Google photo shows up immediately — nothing to resync.
        fake_auth.users[sid]["avatar_url"] = "https://lh3.example/new.jpg"
        profile = (await client.get(f"{BASE}/profiles/{sid}", headers=world.admin)).json()
        assert profile["avatar_url"] == "https://lh3.example/new.jpg"

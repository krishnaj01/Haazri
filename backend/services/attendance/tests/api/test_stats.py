import uuid

import pytest

from app.services.stats_service import projection
from common.security.rbac import Role
from tests.conftest import scan, user


async def _lecture(client, sessions, professor, offering, marks):  # type: ignore[no-untyped-def]
    """A closed lecture; marks = [(headers, confirm)]."""
    s = sessions.add(professor_id=professor, offering_id=offering)
    for headers, confirm in marks:
        s.phase = "START"
        assert (await scan(client, headers, s)).json()["outcome"] == "marked"
        if confirm:
            s.phase = "FINAL"
            assert (await scan(client, headers, s)).json()["outcome"] == "confirmed"
    s.status = "CLOSED"
    return s


@pytest.fixture
async def course(client, sessions, academic):  # type: ignore[no-untyped-def]
    """P teaches O to A (always present), B (2 present, 1 incomplete) and C (never)."""
    pid, p_headers = user(Role.PROFESSOR)
    (a, ah), (b, bh), (c, _) = user(), user(), user()
    offering = uuid.uuid4()
    academic.enrolled[offering] = {a, b, c}
    academic.professors[offering] = [pid]
    plan = [
        [(ah, True), (bh, True)],
        [(ah, True), (bh, True)],
        [(ah, True), (bh, False)],
        [(ah, True)],
    ]
    for marks in plan:
        await _lecture(client, sessions, pid, offering, marks)
    sessions.add(professor_id=pid, offering_id=offering)  # still running: not "held"
    return {"offering": offering, "prof": p_headers, "pid": pid, "a": a, "b": b, "c": c, "bh": bh}


class TestOfferingStats:
    async def test_owner_sees_lectures_students_and_checkins(self, client, course) -> None:
        resp = await client.get(
            f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=course["prof"]
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert (body["held"], body["enrolled"], body["rate"]) == (4, 3, 50.0)
        assert [
            (lec["present"], lec["incomplete"], lec["absent"], lec["rate"])
            for lec in body["lectures"]
        ] == [
            (2, 0, 1, 66.7),
            (2, 0, 1, 66.7),
            (1, 1, 1, 33.3),
            (1, 0, 2, 33.3),
        ]
        assert [
            (s["student"]["id"], s["attended"], s["incomplete"], s["percentage"])
            for s in body["students"]
        ] == [
            (str(course["c"]), 0, 0, 0.0),
            (str(course["b"]), 2, 1, 50.0),
            (str(course["a"]), 4, 0, 100.0),
        ]
        checkins = {b["label"]: b["count"] for b in body["checkin_minutes"]}
        assert sum(checkins.values()) == 7 and checkins["<1"] == 7

    async def test_other_professor_gets_404(self, client, course) -> None:
        _, other = user(Role.PROFESSOR)
        resp = await client.get(
            f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=other
        )
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "offering_not_found"

    async def test_admin_sees_any(self, client, course) -> None:
        _, admin = user(Role.ADMIN)
        resp = await client.get(
            f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=admin
        )
        assert resp.status_code == 200 and resp.json()["held"] == 4

    async def test_unknown_offering(self, client, academic) -> None:
        _, admin = user(Role.ADMIN)
        missing = uuid.uuid4()
        academic.unknown.add(missing)
        resp = await client.get(f"/api/v1/attendance/stats/offerings/{missing}", headers=admin)
        assert resp.status_code == 404

    async def test_no_lectures_yet(self, client, academic) -> None:
        pid, prof = user(Role.PROFESSOR)
        offering = uuid.uuid4()
        academic.professors[offering] = [pid]
        body = (
            await client.get(f"/api/v1/attendance/stats/offerings/{offering}", headers=prof)
        ).json()
        assert (body["held"], body["rate"], body["lectures"], body["students"]) == (0, 0.0, [], [])

    async def test_bad_id_is_422(self, client) -> None:
        _, admin = user(Role.ADMIN)
        assert (
            await client.get("/api/v1/attendance/stats/offerings/nope", headers=admin)
        ).status_code == 422


class TestOverview:
    async def test_professor_scope_rates_and_at_risk(self, client, sessions, course) -> None:
        other_pid, _ = user(Role.PROFESSOR)
        await _lecture(client, sessions, other_pid, uuid.uuid4(), [])  # someone else's lecture
        resp = await client.get("/api/v1/attendance/stats/overview", headers=course["prof"])
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert (body["lectures_held"], body["present"], body["incomplete"], body["rate"]) == (
            4,
            6,
            1,
            50.0,
        )
        assert [
            (c["offering_id"], c["held"], c["enrolled"], c["rate"]) for c in body["courses"]
        ] == [(str(course["offering"]), 4, 3, 50.0)]
        assert [(r["student"]["id"], r["percentage"]) for r in body["at_risk"]] == [
            (str(course["c"]), 0.0),
            (str(course["b"]), 50.0),
        ]
        assert len(body["daily"]) == 90 and body["daily"][-1] == {
            "date": body["daily"][-1]["date"],
            "lectures": 4,
            "present": 6,
        }
        assert [w["rate"] for w in body["weekly"]] == [50.0]

    async def test_admin_sees_every_lecture(self, client, sessions, course) -> None:
        await _lecture(client, sessions, uuid.uuid4(), uuid.uuid4(), [])
        _, admin = user(Role.ADMIN)
        body = (
            await client.get("/api/v1/attendance/stats/overview", headers=admin, params={"days": 7})
        ).json()
        assert body["lectures_held"] == 5 and body["days"] == 7 and len(body["daily"]) == 7

    async def test_empty(self, client) -> None:
        _, prof = user(Role.PROFESSOR)
        body = (await client.get("/api/v1/attendance/stats/overview", headers=prof)).json()
        assert (body["lectures_held"], body["rate"], body["courses"], body["at_risk"]) == (
            0,
            0.0,
            [],
            [],
        )

    @pytest.mark.parametrize("days", [0, 6, 366])
    async def test_days_validated(self, client, days) -> None:
        _, admin = user(Role.ADMIN)
        resp = await client.get(
            "/api/v1/attendance/stats/overview", headers=admin, params={"days": days}
        )
        assert resp.status_code == 422


class TestMyStats:
    async def test_weekly_counts(self, client, course) -> None:
        resp = await client.get("/api/v1/attendance/me/stats", headers=course["bh"])
        assert resp.status_code == 200, resp.text
        weeks = resp.json()["weeks"]
        assert len(weeks) == 12
        assert [(w["held"], w["present"], w["incomplete"]) for w in weeks[-1:]] == [(4, 2, 1)]
        assert all(w["held"] == 0 for w in weeks[:-1])

    async def test_not_enrolled_anywhere(self, client) -> None:
        _, me = user()
        weeks = (
            await client.get("/api/v1/attendance/me/stats", headers=me, params={"weeks": 4})
        ).json()["weeks"]
        assert len(weeks) == 4 and all(w["held"] == 0 for w in weeks)

    @pytest.mark.parametrize("weeks", [0, 53])
    async def test_weeks_validated(self, client, weeks) -> None:
        _, me = user()
        resp = await client.get("/api/v1/attendance/me/stats", headers=me, params={"weeks": weeks})
        assert resp.status_code == 422


class TestRbac:
    @pytest.mark.parametrize(
        ("role", "path", "status"),
        [
            (Role.STUDENT, "/api/v1/attendance/stats/overview", 403),
            (Role.STUDENT, f"/api/v1/attendance/stats/offerings/{uuid.uuid4()}", 403),
            (Role.PROFESSOR, "/api/v1/attendance/me/stats", 403),
            (Role.ADMIN, "/api/v1/attendance/me/stats", 403),
        ],
    )
    async def test_role_matrix(self, client, role, path, status) -> None:
        _, headers = user(role)
        assert (await client.get(path, headers=headers)).status_code == status

    @pytest.mark.parametrize(
        "path",
        [
            "/api/v1/attendance/me/stats",
            "/api/v1/attendance/stats/overview",
            f"/api/v1/attendance/stats/offerings/{uuid.uuid4()}",
        ],
    )
    async def test_requires_login(self, client, path) -> None:
        assert (await client.get(path)).status_code == 401


@pytest.mark.parametrize(
    ("present", "held", "can_miss", "need"),
    [
        (9, 11, 1, None),
        (8, 11, None, 1),
        (3, 4, 0, None),
        (0, 4, None, 12),
        (0, 0, None, None),
        (4, 4, 1, None),
    ],
)
def test_projection(present, held, can_miss, need) -> None:
    p = projection(present, held, 75.0)
    assert (p.can_miss, p.need_in_a_row) == (can_miss, need)


class TestStreaksAndSlots:
    async def test_offering_standings_carry_streaks_and_projection(self, client, course) -> None:
        body = (
            await client.get(
                f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=course["prof"]
            )
        ).json()
        got = {
            s["student"]["id"]: (s["current_streak"], s["longest_streak"], s["projection"])
            for s in body["students"]
        }
        assert got[str(course["a"])] == (0, 0, {"can_miss": 1, "need_in_a_row": None})
        assert got[str(course["b"])] == (2, 2, {"can_miss": None, "need_in_a_row": 4})
        assert got[str(course["c"])] == (4, 4, {"can_miss": None, "need_in_a_row": 12})
        assert (
            len(body["slots"]) == 1
            and body["slots"][0]["lectures"] == 4
            and body["slots"][0]["rate"] == 50.0
        )

    async def test_overview_flags_streaks(self, client, course) -> None:
        body = (
            await client.get("/api/v1/attendance/stats/overview", headers=course["prof"])
        ).json()
        assert [(s["student"]["id"], s["current_streak"]) for s in body["streaks"]] == [
            (str(course["c"]), 4)
        ]
        assert sum(s["lectures"] for s in body["slots"]) == 4


class TestMyCourse:
    async def test_every_held_lecture_with_my_outcome(self, client, course) -> None:
        resp = await client.get(
            f"/api/v1/attendance/me/offerings/{course['offering']}", headers=course["bh"]
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert [lec["outcome"] for lec in body["lectures"]] == [
            "present",
            "present",
            "incomplete",
            "absent",
        ]
        assert (
            body["lectures"][-1]["checkin_minutes"] is None
            and body["lectures"][0]["checkin_minutes"] == 0.0
        )
        assert (body["held"], body["present"], body["incomplete"], body["absent"]) == (4, 2, 1, 1)
        assert (body["percentage"], body["class_rate"], body["current_streak"]) == (50.0, 50.0, 2)
        assert body["projection"] == {"can_miss": None, "need_in_a_row": 4}
        assert [lec["lecture_rate"] for lec in body["lectures"]] == [66.7, 66.7, 33.3, 33.3]

    async def test_other_courses_are_404(self, client, course) -> None:
        _, stranger = user()
        resp = await client.get(
            f"/api/v1/attendance/me/offerings/{course['offering']}", headers=stranger
        )
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "offering_not_found"

    async def test_bad_id_is_422(self, client) -> None:
        _, me = user()
        assert (
            await client.get("/api/v1/attendance/me/offerings/x", headers=me)
        ).status_code == 422


class TestStudentReport:
    async def test_professor_sees_own_courses(self, client, course, academic) -> None:
        other = uuid.uuid4()  # B is also in a course this professor doesn't teach
        academic.enrolled[other] = {course["b"]}
        resp = await client.get(
            f"/api/v1/attendance/stats/students/{course['b']}", headers=course["prof"]
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert [c["offering_id"] for c in body["courses"]] == [str(course["offering"])]
        assert (body["held"], body["present"], body["percentage"]) == (4, 2, 50.0)

    async def test_admin_sees_every_course(self, client, course, academic) -> None:
        academic.enrolled[uuid.uuid4()] = {course["b"]}
        _, admin = user(Role.ADMIN)
        body = (
            await client.get(f"/api/v1/attendance/stats/students/{course['b']}", headers=admin)
        ).json()
        assert len(body["courses"]) == 2

    async def test_unrelated_professor_gets_404(self, client, course) -> None:
        _, other = user(Role.PROFESSOR)
        resp = await client.get(f"/api/v1/attendance/stats/students/{course['b']}", headers=other)
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "student_not_found"

    async def test_student_with_no_courses_is_404(self, client) -> None:
        _, admin = user(Role.ADMIN)
        assert (
            await client.get(f"/api/v1/attendance/stats/students/{uuid.uuid4()}", headers=admin)
        ).status_code == 404

    @pytest.mark.parametrize("role", [Role.STUDENT])
    async def test_students_cannot_read_others(self, client, course, role) -> None:
        _, h = user(role)
        assert (
            await client.get(f"/api/v1/attendance/stats/students/{course['b']}", headers=h)
        ).status_code == 403

    async def test_login_required(self, client) -> None:
        assert (
            await client.get(f"/api/v1/attendance/stats/students/{uuid.uuid4()}")
        ).status_code == 401
        assert (
            await client.get(f"/api/v1/attendance/me/offerings/{uuid.uuid4()}")
        ).status_code == 401


async def test_open_lecture_outsiders_dont_count(client, sessions, academic) -> None:
    """Outsiders at an open lecture count as present, not in the enrolled rate or their report."""
    pid, prof = user(Role.PROFESSOR)
    (a, _), (x, xh) = user(), user()
    offering = uuid.uuid4()
    academic.enrolled[offering] = {a}
    academic.professors[offering] = [pid]
    await _lecture(client, sessions, pid, offering, [(xh, True)])  # only the outsider came
    body = (await client.get(f"/api/v1/attendance/stats/offerings/{offering}", headers=prof)).json()
    lec = body["lectures"][0]
    assert (lec["present"], lec["absent"], lec["rate"], body["rate"]) == (1, 1, 0.0, 0.0)
    assert (
        await client.get(f"/api/v1/attendance/me/offerings/{offering}", headers=xh)
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/attendance/stats/students/{x}", headers=prof)
    ).status_code == 404


async def test_student_report_across_several_courses(client, sessions, academic) -> None:
    """Several courses with lectures each (the per-course standings share one DB session)."""
    sid, sh = user()
    _, admin = user(Role.ADMIN)
    for _ in range(4):
        offering = uuid.uuid4()
        academic.enrolled[offering] = {sid}
        for confirm in (True, False):
            await _lecture(client, sessions, uuid.uuid4(), offering, [(sh, confirm)])
    resp = await client.get(f"/api/v1/attendance/stats/students/{sid}", headers=admin)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert (len(body["courses"]), body["held"], body["present"], body["percentage"]) == (
        4,
        8,
        4,
        50.0,
    )


class TestOfferingThreshold:
    """An offering's own required % (academic) replaces the global one in every view."""

    async def test_lower_threshold_changes_at_risk_and_projection(
        self, client, course, academic
    ) -> None:
        academic.thresholds[course["offering"]] = 40.0
        body = (
            await client.get("/api/v1/attendance/stats/overview", headers=course["prof"])
        ).json()
        assert [(r["student"]["id"], r["threshold"]) for r in body["at_risk"]] == [
            (str(course["c"]), 40.0)
        ]
        mine = (
            await client.get(
                f"/api/v1/attendance/me/offerings/{course['offering']}", headers=course["bh"]
            )
        ).json()
        assert mine["threshold"] == 40.0
        assert mine["projection"] == {"can_miss": 1, "need_in_a_row": None}
        stats = (
            await client.get(
                f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=course["prof"]
            )
        ).json()
        assert stats["threshold"] == 40.0
        assert {s["threshold"] for s in stats["students"]} == {40.0}

    async def test_global_threshold_without_override(self, client, course) -> None:
        stats = (
            await client.get(
                f"/api/v1/attendance/stats/offerings/{course['offering']}", headers=course["prof"]
            )
        ).json()
        assert stats["threshold"] == 75.0

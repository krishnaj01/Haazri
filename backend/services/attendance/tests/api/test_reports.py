import csv
import io
import json
import uuid

from sqlalchemy import select

from app.models import Attendance, AttendanceEvent, AttendanceStatus
from common.audit import AuditEvent
from common.security.rbac import Role
from tests.conftest import scan, user


async def _mark(client, sessions, headers, s=None, *, confirm=False):  # type: ignore[no-untyped-def]
    s = s or sessions.add()
    s.phase = "START"
    assert (await scan(client, headers, s)).json()["outcome"] == "marked"
    if confirm:
        s.phase = "FINAL"
        assert (await scan(client, headers, s)).json()["outcome"] == "confirmed"
    return s


class TestMyAttendance:
    async def test_history_enriched_and_scoped(self, client, sessions) -> None:
        _, me = user()
        _, other = user()
        mine = await _mark(client, sessions, me, confirm=True)
        await _mark(client, sessions, other)
        page = (await client.get("/api/v1/attendance/me", headers=me)).json()
        assert page["total"] == 1
        item = page["items"][0]
        assert item["status"] == "CONFIRMED" and item["session"]["course_code"] == mine.course_code

    async def test_filters(self, client, sessions) -> None:
        _, me = user()
        a = await _mark(client, sessions, me, confirm=True)
        await _mark(client, sessions, me)
        assert (
            await client.get("/api/v1/attendance/me", headers=me, params={"status": "TEMPORARY"})
        ).json()["total"] == 1
        assert (
            await client.get(
                "/api/v1/attendance/me", headers=me, params={"offering_id": str(a.offering_id)}
            )
        ).json()["total"] == 1

    async def test_summary_percentages(self, client, sessions) -> None:
        _, me = user()
        course = uuid.uuid4()
        for confirm in (True, True, False):
            await _mark(client, sessions, me, sessions.add(offering_id=course), confirm=confirm)
        sessions.held[course] = 4
        summary = (await client.get("/api/v1/attendance/me/summary", headers=me)).json()
        assert summary == [
            {
                "offering_id": str(course),
                "course_code": f"C-{str(course)[:4]}",
                "course_name": "Course",
                "semester": "2026-ODD",
                "enrolled": False,
                "lectures_held": 4,
                "confirmed": 2,
                "expired": 0,
                "temporary": 1,
                "percentage": 50.0,
            }
        ]

    async def test_summary_includes_enrolled_without_attendance(
        self, client, sessions, academic
    ) -> None:
        sid, me = user()
        quiet = uuid.uuid4()
        academic.enrolled[quiet] = {sid}
        sessions.held[quiet] = 3
        summary = (await client.get("/api/v1/attendance/me/summary", headers=me)).json()
        assert [
            (c["offering_id"], c["enrolled"], c["lectures_held"], c["percentage"]) for c in summary
        ] == [(str(quiet), True, 3, 0.0)]

    async def test_summary_no_lectures_held(self, client, sessions) -> None:
        _, me = user()
        await _mark(client, sessions, me)
        assert (await client.get("/api/v1/attendance/me/summary", headers=me)).json()[0][
            "percentage"
        ] == 0.0

    async def test_professor_has_no_personal_history(self, client) -> None:
        _, prof = user(Role.PROFESSOR)
        assert (await client.get("/api/v1/attendance/me", headers=prof)).status_code == 403


class TestSessionRoster:
    async def test_owner_sees_roster_with_names(self, client, sessions, auth) -> None:
        prof_id, prof = user(Role.PROFESSOR)
        s = sessions.add(professor_id=prof_id)
        alice_id, alice = user()
        auth.names[alice_id] = {
            "id": str(alice_id),
            "name": "Alice",
            "email": "alice@iitbhilai.ac.in",
        }
        await _mark(client, sessions, alice, s, confirm=True)
        _, bob = user()
        await _mark(client, sessions, bob, s)

        body = (await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=prof)).json()
        assert body["counts"] == {"temporary": 1, "confirmed": 1, "expired": 0}
        assert body["session"]["course_code"] == s.course_code
        names = {r["student"]["name"] for r in body["records"]}
        assert "Alice" in names and len(body["records"]) == 2

    async def test_roster_lists_enrolled_absentees(self, client, sessions, academic) -> None:
        prof_id, prof = user(Role.PROFESSOR)
        s = sessions.add(professor_id=prof_id)
        here_id, here = user()
        away_id, _ = user()
        academic.enrolled[s.offering_id] = {here_id, away_id}
        await _mark(client, sessions, here, s)
        body = (await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=prof)).json()
        assert [p["id"] for p in body["absent"]] == [str(away_id)]
        csv_text = (
            await client.get(f"/api/v1/attendance/sessions/{s.id}/export.csv", headers=prof)
        ).text
        assert "ABSENT" in csv_text

    async def test_roster_and_absentees_carry_avatar(
        self, client, sessions, auth, academic
    ) -> None:
        prof_id, prof = user(Role.PROFESSOR)
        s = sessions.add(professor_id=prof_id)
        here_id, here = user()
        away_id, _ = user()
        academic.enrolled[s.offering_id] = {here_id, away_id}
        for uid, photo in ((here_id, "here.jpg"), (away_id, "away.jpg")):
            auth.names[uid] = {
                "id": str(uid),
                "name": "Student",
                "email": f"{uid.hex[:8]}@iitbhilai.ac.in",
                "avatar_url": f"https://lh3.example/{photo}",
            }
        await _mark(client, sessions, here, s)
        body = (await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=prof)).json()
        assert body["records"][0]["student"]["avatar_url"] == "https://lh3.example/here.jpg"
        assert body["absent"][0]["avatar_url"] == "https://lh3.example/away.jpg"

    async def test_co_professor_sees_roster(self, client, sessions) -> None:
        s = sessions.add()
        co_id, co = user(Role.PROFESSOR)
        sessions.sessions[s.id].professor_id = s.professor_id
        orig = s.as_dict

        def with_co():  # type: ignore[no-untyped-def]
            d = orig()
            d["professor_ids"].append(str(co_id))
            return d

        s.as_dict = with_co  # type: ignore[method-assign]
        assert (
            await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=co)
        ).status_code == 200

    async def test_other_professor_gets_404(self, client, sessions) -> None:
        s = sessions.add(professor_id=uuid.uuid4())
        _, intruder = user(Role.PROFESSOR)
        resp = await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=intruder)
        assert resp.status_code == 404

    async def test_admin_sees_any(self, client, sessions) -> None:
        s = sessions.add()
        _, admin = user(Role.ADMIN)
        assert (
            await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=admin)
        ).status_code == 200

    async def test_unknown_session(self, client) -> None:
        _, admin = user(Role.ADMIN)
        assert (
            await client.get(f"/api/v1/attendance/sessions/{uuid.uuid4()}", headers=admin)
        ).status_code == 404

    async def test_student_cannot_view_roster(self, client, sessions) -> None:
        s = sessions.add()
        _, student = user()
        assert (
            await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=student)
        ).status_code == 403

    async def test_csv_export(self, client, sessions, auth) -> None:
        prof_id, prof = user(Role.PROFESSOR)
        s = sessions.add(professor_id=prof_id)
        alice_id, alice = user()
        auth.names[alice_id] = {
            "id": str(alice_id),
            "name": "Alice",
            "email": "alice@iitbhilai.ac.in",
        }
        await _mark(client, sessions, alice, s, confirm=True)
        resp = await client.get(f"/api/v1/attendance/sessions/{s.id}/export.csv", headers=prof)
        assert resp.headers["content-type"].startswith("text/csv")
        assert f'filename="{s.course_code}_' in resp.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(resp.text)))
        assert rows[0][:3] == ["name", "email", "status"]
        assert rows[1][:3] == ["Alice", "alice@iitbhilai.ac.in", "CONFIRMED"]


class TestInternal:
    async def test_expire_is_idempotent(self, client, sessions, internal, db, redis) -> None:
        s = sessions.add()
        for confirm in (True, False, False):
            _, h = user()
            await _mark(client, sessions, h, s, confirm=confirm)
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"session:{s.id}")

        first = await client.post(f"/internal/sessions/{s.id}/expire", headers=internal)
        assert first.json() == {"expired": 2}
        assert (
            await client.post(f"/internal/sessions/{s.id}/expire", headers=internal)
        ).json() == {"expired": 0}

        statuses = sorted((await db.scalars(select(Attendance.status))).all())
        assert statuses == [
            AttendanceStatus.CONFIRMED,
            AttendanceStatus.EXPIRED,
            AttendanceStatus.EXPIRED,
        ]
        assert (
            await db.scalars(
                select(AttendanceEvent.event_type).where(
                    AttendanceEvent.event_type == "ATTENDANCE_EXPIRED"
                )
            )
        ).all() == ["ATTENDANCE_EXPIRED"] * 2
        assert (
            await db.scalars(
                select(AuditEvent.event_type).where(AuditEvent.event_type == "ATTENDANCE_EXPIRED")
            )
        ).all() == ["ATTENDANCE_EXPIRED"]
        msg = None
        for _ in range(5):
            msg = msg or await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.05)
        assert json.loads(msg["data"]) == {
            "type": "counts",
            "temporary": 0,
            "confirmed": 1,
            "expired": 2,
        }

    async def test_counts(self, client, sessions, internal) -> None:
        s = sessions.add()
        _, h = user()
        await _mark(client, sessions, h, s)
        resp = await client.get(f"/internal/sessions/{s.id}/counts", headers=internal)
        assert resp.json() == {"temporary": 1, "confirmed": 0, "expired": 0}
        empty = await client.get(f"/internal/sessions/{uuid.uuid4()}/counts", headers=internal)
        assert empty.json() == {"temporary": 0, "confirmed": 0, "expired": 0}

    async def test_guarded(self, client) -> None:
        assert (await client.post(f"/internal/sessions/{uuid.uuid4()}/expire")).status_code == 403

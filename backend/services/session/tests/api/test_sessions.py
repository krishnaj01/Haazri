import json
import uuid

import pytest
from sqlalchemy import select

from app.services.qr import QRCodec
from common.audit import AuditEvent
from common.security.rbac import Role
from tests.conftest import QR_KEY, live_session

SESSIONS = "/api/v1/sessions"


class TestCreate:
    async def test_professor_creates_for_own_course(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        resp = await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        assert resp.status_code == 201
        body = resp.json()
        assert body["status"] == "CREATED" and body["course_code"] == course.code
        assert "room" not in body
        assert body["started_at"] is None

    async def test_other_professors_course(self, client, world) -> None:
        owner, _ = world.professor()
        _, intruder = world.professor()
        course = await world.course(owner)
        resp = await client.post(SESSIONS, headers=intruder, json={"offering_id": str(course.id)})
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "offering_not_found"

    async def test_admin_can_create_for_any_course(self, client, world) -> None:
        owner, _ = world.professor()
        _, admin = world.admin()
        course = await world.course(owner)
        resp = await client.post(SESSIONS, headers=admin, json={"offering_id": str(course.id)})
        assert resp.status_code == 201 and resp.json()["professor_id"] == str(owner)

    async def test_inactive_course(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof, active=False)
        resp = await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        assert resp.json()["error"]["code"] == "offering_inactive"

    async def test_unknown_offering(self, client, world) -> None:
        _, headers = world.professor()
        resp = await client.post(SESSIONS, headers=headers, json={"offering_id": str(uuid.uuid4())})
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "offering_not_found"

    async def test_snapshot_and_open_to_all(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof, code="CS301")
        body = (
            await client.post(
                SESSIONS, headers=headers, json={"offering_id": str(course.id), "open_to_all": True}
            )
        ).json()
        assert body["open_to_all"] is True and body["semester_name"] == "Monsoon 2026"
        assert body["course_code"] == "CS301" and body["professor_ids"] == [str(prof)]

    async def test_co_professor_can_run_lecture(self, client, world, fake_academic) -> None:
        p1, h1 = world.professor()
        p2, h2 = world.professor()
        course = await world.course(p1)
        fake_academic.offerings[course.id].professor_ids.append(p2)
        s = (await client.post(SESSIONS, headers=h2, json={"offering_id": str(course.id)})).json()
        assert s["professor_id"] == str(p2)
        assert (await client.post(f"{SESSIONS}/{s['id']}/start", headers=h1)).status_code == 200
        listed = (await client.get(SESSIONS, headers=h1)).json()
        assert [x["id"] for x in listed["items"]] == [s["id"]]

    async def test_one_open_lecture_per_course(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        dup = await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        assert dup.status_code == 409 and dup.json()["error"]["code"] == "session_already_open"

    async def test_new_lecture_after_close(self, client, world) -> None:
        s, headers = await live_session(client, world, end=True)
        await client.post(f"{SESSIONS}/{s['id']}/close", headers=headers)
        again = await client.post(SESSIONS, headers=headers, json={"offering_id": s["offering_id"]})
        assert again.status_code == 201

    async def test_student_cannot_create(self, client, world) -> None:
        prof, _ = world.professor()
        _, student = world.student()
        course = await world.course(prof)
        assert (
            await client.post(SESSIONS, headers=student, json={"offering_id": str(course.id)})
        ).status_code == 403


class TestLifecycle:
    async def test_full_lifecycle_records_timestamps(self, client, world, db, redis) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        pubsub = redis.pubsub()
        s = (
            await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        ).json()
        await pubsub.subscribe(f"session:{s['id']}")

        started = (await client.post(f"{SESSIONS}/{s['id']}/start", headers=headers)).json()
        assert started["status"] == "ACTIVE" and started["started_at"]
        ended = (
            await client.post(
                f"{SESSIONS}/{s['id']}/end", headers=headers, json={"final_window_seconds": 120}
            )
        ).json()
        assert ended["status"] == "FINAL_VERIFICATION" and ended["ended_at"]
        assert ended["final_verification_expires_at"] > ended["ended_at"]
        closed = (await client.post(f"{SESSIONS}/{s['id']}/close", headers=headers)).json()
        assert closed["status"] == "CLOSED" and closed["closed_at"]
        assert started["started_at"] <= ended["ended_at"] <= closed["closed_at"]

        statuses = []
        for _ in range(10):
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.05)
            if msg:
                statuses.append(json.loads(msg["data"])["session"]["status"])
        assert statuses == ["ACTIVE", "FINAL_VERIFICATION", "CLOSED"]
        events = (await db.scalars(select(AuditEvent.event_type).order_by(AuditEvent.ts))).all()
        assert events == [
            "SESSION_CREATED",
            "SESSION_STARTED",
            "FINAL_VERIFICATION_STARTED",
            "SESSION_CLOSED",
        ]

    @pytest.mark.parametrize(
        ("steps", "action"),
        [
            ([], "end"),
            ([], "close"),
            (["start"], "start"),
            (["start"], "close"),
            (["start", "end"], "start"),
            (["start", "end"], "end"),
            (["start", "end", "close"], "close"),
        ],
    )
    async def test_invalid_transitions(self, client, world, steps, action) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        s = (
            await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        ).json()
        for step in steps:
            assert (
                await client.post(f"{SESSIONS}/{s['id']}/{step}", headers=headers, json={})
            ).status_code == 200
        resp = await client.post(f"{SESSIONS}/{s['id']}/{action}", headers=headers, json={})
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "invalid_transition"

    @pytest.mark.parametrize("window", [5, 99999])
    async def test_final_window_bounds(self, client, world, window) -> None:
        s, headers = await live_session(client, world)
        resp = await client.post(
            f"{SESSIONS}/{s['id']}/end", headers=headers, json={"final_window_seconds": window}
        )
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "invalid_final_window"

    async def test_end_without_body_uses_default(self, client, world) -> None:
        s, headers = await live_session(client, world)
        assert (await client.post(f"{SESSIONS}/{s['id']}/end", headers=headers)).status_code == 200

    @pytest.mark.parametrize("action", ["start", "end", "close", "ws-ticket"])
    async def test_ownership_enforced(self, client, world, action) -> None:
        s, _ = await live_session(client, world)
        _, other = world.professor()
        resp = await client.post(f"{SESSIONS}/{s['id']}/{action}", headers=other, json={})
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "session_not_found"

    async def test_admin_can_manage_any(self, client, world) -> None:
        s, _ = await live_session(client, world)
        _, admin = world.admin()
        assert (
            await client.post(f"{SESSIONS}/{s['id']}/end", headers=admin, json={})
        ).status_code == 200

    async def test_unknown_session(self, client, world) -> None:
        _, headers = world.professor()
        assert (
            await client.post(f"{SESSIONS}/{uuid.uuid4()}/start", headers=headers)
        ).status_code == 404


class TestListing:
    async def test_professor_sees_own_admin_sees_all(self, client, world) -> None:
        mine, h1 = await live_session(client, world)
        await live_session(client, world)
        _, admin = world.admin()
        assert [s["id"] for s in (await client.get(SESSIONS, headers=h1)).json()["items"]] == [
            mine["id"]
        ]
        assert (await client.get(SESSIONS, headers=admin)).json()["total"] == 2

    async def test_status_and_course_filters(self, client, world) -> None:
        s, headers = await live_session(client, world, end=True)
        by_status = await client.get(
            SESSIONS, headers=headers, params={"status": ["FINAL_VERIFICATION", "CLOSED"]}
        )
        assert by_status.json()["total"] == 1
        assert (await client.get(SESSIONS, headers=headers, params={"status": "ACTIVE"})).json()[
            "total"
        ] == 0
        assert (
            await client.get(SESSIONS, headers=headers, params={"offering_id": s["offering_id"]})
        ).json()["total"] == 1

    async def test_students_see_only_live(self, client, world) -> None:
        live, _ = await live_session(client, world)
        prof, headers = world.professor()
        course = await world.course(prof)
        await client.post(
            SESSIONS, headers=headers, json={"offering_id": str(course.id)}
        )  # CREATED, not live
        _, student = world.student()
        resp = await client.get(f"{SESSIONS}/live", headers=student)
        assert [s["id"] for s in resp.json()["items"]] == [live["id"]]
        # Professors only see their own live lectures.
        assert (await client.get(f"{SESSIONS}/live", headers=headers)).json()["total"] == 0
        assert (await client.get(SESSIONS, headers=student)).status_code == 403
        assert (await client.get(f"{SESSIONS}/{live['id']}", headers=student)).status_code == 403

    async def test_get_one(self, client, world) -> None:
        s, headers = await live_session(client, world)
        assert (await client.get(f"{SESSIONS}/{s['id']}", headers=headers)).json()["id"] == s["id"]


class TestQREndpoint:
    async def test_qr_phase_follows_status(self, client, world, settings) -> None:
        s, headers = await live_session(client, world)
        qr = (await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)).json()
        assert qr["phase"] == "START" and qr["rotation_seconds"] == settings.qr_rotation_seconds
        assert qr["url"] == f"https://app.test/scan?t={qr['token']}"
        assert qr["expires_at"] - qr["issued_at"] == settings.qr_rotation_seconds * 1000
        assert qr["issued_at"] <= qr["server_time"] < qr["expires_at"]
        assert QRCodec.peek(qr["token"]).session_id == s["id"]

        await client.post(f"{SESSIONS}/{s['id']}/end", headers=headers, json={})
        final = (await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)).json()
        assert final["phase"] == "FINAL" and final["token"] != qr["token"]

    async def test_no_qr_when_not_live(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        s = (
            await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        ).json()
        resp = await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "session_not_live"

    async def test_student_cannot_fetch_qr(self, client, world) -> None:
        s, _ = await live_session(client, world)
        _, student = world.student()
        assert (await client.get(f"{SESSIONS}/{s['id']}/qr", headers=student)).status_code == 403

    async def test_qr_secret_encrypted_at_rest(self, client, world, db) -> None:
        from app.models import LectureSession
        from app.services.qr import SecretBox

        s, _ = await live_session(client, world)
        row = await db.get(LectureSession, uuid.UUID(s["id"]))
        assert len(SecretBox(QR_KEY).open(row.qr_secret)) == 64
        assert row.qr_secret != SecretBox(QR_KEY).open(row.qr_secret)


async def test_ws_ticket_issued(client, world, redis) -> None:
    s, headers = await live_session(client, world)
    resp = await client.post(f"{SESSIONS}/{s['id']}/ws-ticket", headers=headers)
    assert resp.status_code == 201
    stored = json.loads(await redis.get(f"ws:ticket:{resp.json()['ticket']}"))
    assert stored["session_id"] == s["id"]


async def test_rbac_requires_auth(client) -> None:
    for method, path in [
        ("GET", SESSIONS),
        ("POST", SESSIONS),
        ("GET", f"{SESSIONS}/live"),
    ]:
        assert (await client.request(method, path, json={})).status_code == 401


@pytest.mark.parametrize("role", [Role.STUDENT])
async def test_students_cannot_manage(client, world, role) -> None:
    s, _ = await live_session(client, world)
    _, headers = world.user(role)
    for action in ("start", "end", "close", "reopen-check-in", "stop-check-in"):
        assert (
            await client.post(f"{SESSIONS}/{s['id']}/{action}", headers=headers, json={})
        ).status_code == 403


class TestEnrollmentScoping:
    async def test_live_list_only_enrolled_or_open(self, client, world, fake_academic) -> None:
        fake_academic.strict = True
        enrolled_live, _ = await live_session(client, world)
        other_live, _ = await live_session(client, world)
        prof, ph = world.professor()
        open_course = await world.course(prof)
        opened = (
            await client.post(
                SESSIONS, headers=ph, json={"offering_id": str(open_course.id), "open_to_all": True}
            )
        ).json()
        await client.post(f"{SESSIONS}/{opened['id']}/start", headers=ph)
        sid, student = world.student()
        fake_academic.enrolled.add((uuid.UUID(enrolled_live["offering_id"]), sid))
        page = (await client.get(f"{SESSIONS}/live", headers=student)).json()
        ids = {s["id"] for s in page["items"]}
        assert ids == {enrolled_live["id"], opened["id"]} and other_live["id"] not in ids


class TestCheckInWindow:
    """The check-in QR is timed (CHECK_IN_WINDOW) and can be reopened while ACTIVE."""

    async def _close_check_in(self, db, session_id: str) -> None:  # type: ignore[no-untyped-def]
        from datetime import timedelta

        from app.models import LectureSession
        from common.time import utcnow

        row = await db.get(LectureSession, uuid.UUID(session_id), populate_existing=True)
        row.check_in_closes_at = utcnow() - timedelta(seconds=1)
        await db.commit()

    async def test_start_sets_close_time(self, client, world, settings) -> None:
        from datetime import datetime

        s, _ = await live_session(client, world)
        started = datetime.fromisoformat(s["started_at"])
        closes = datetime.fromisoformat(s["check_in_closes_at"])
        assert (closes - started).total_seconds() == settings.check_in_window_seconds

    async def test_qr_hidden_after_window(self, client, world, db) -> None:
        s, headers = await live_session(client, world)
        assert (await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)).status_code == 200
        await self._close_check_in(db, s["id"])
        resp = await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "check_in_closed"

    async def test_reopen_shows_qr_again_and_audits(self, client, world, db, settings) -> None:
        from datetime import datetime

        s, headers = await live_session(client, world)
        await self._close_check_in(db, s["id"])
        resp = await client.post(f"{SESSIONS}/{s['id']}/reopen-check-in", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        closes = datetime.fromisoformat(body["check_in_closes_at"])
        assert closes > datetime.fromisoformat(s["check_in_closes_at"])
        qr = await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)
        assert qr.status_code == 200 and qr.json()["phase"] == "START"
        events = (
            (
                await db.execute(
                    select(AuditEvent).where(AuditEvent.event_type == "CHECK_IN_REOPENED")
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].meta["check_in_window_seconds"] == settings.check_in_window_seconds

    async def test_reopen_only_while_active(self, client, world) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        created = (
            await client.post(SESSIONS, headers=headers, json={"offering_id": str(course.id)})
        ).json()
        resp = await client.post(f"{SESSIONS}/{created['id']}/reopen-check-in", headers=headers)
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "check_in_not_reopenable"

    async def test_reopen_after_final_check_started(self, client, world) -> None:
        s, headers = await live_session(client, world, end=True)
        resp = await client.post(f"{SESSIONS}/{s['id']}/reopen-check-in", headers=headers)
        assert resp.json()["error"]["code"] == "check_in_not_reopenable"

    async def test_other_professor_gets_404(self, client, world) -> None:
        s, _ = await live_session(client, world)
        _, intruder = world.professor()
        resp = await client.post(f"{SESSIONS}/{s['id']}/reopen-check-in", headers=intruder)
        assert resp.status_code == 404

    async def test_admin_may_reopen(self, client, world, db) -> None:
        s, _ = await live_session(client, world)
        await self._close_check_in(db, s["id"])
        _, admin = world.admin()
        resp = await client.post(f"{SESSIONS}/{s['id']}/reopen-check-in", headers=admin)
        assert resp.status_code == 200


class TestStopCheckIn:
    async def test_stop_hides_qr_and_audits(self, client, world, db) -> None:
        from datetime import datetime

        s, headers = await live_session(client, world)
        resp = await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=headers)
        assert resp.status_code == 200, resp.text
        closes = datetime.fromisoformat(resp.json()["check_in_closes_at"])
        assert closes < datetime.fromisoformat(s["check_in_closes_at"])
        qr = await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)
        assert qr.status_code == 409 and qr.json()["error"]["code"] == "check_in_closed"
        events = (
            (
                await db.execute(
                    select(AuditEvent).where(AuditEvent.event_type == "CHECK_IN_STOPPED")
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1

    async def test_stop_is_idempotent(self, client, world, db) -> None:
        s, headers = await live_session(client, world)
        first = await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=headers)
        again = await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=headers)
        assert again.status_code == 200
        assert again.json()["check_in_closes_at"] == first.json()["check_in_closes_at"]
        events = (
            (
                await db.execute(
                    select(AuditEvent).where(AuditEvent.event_type == "CHECK_IN_STOPPED")
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1

    async def test_stop_then_reopen(self, client, world) -> None:
        s, headers = await live_session(client, world)
        await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=headers)
        await client.post(f"{SESSIONS}/{s['id']}/reopen-check-in", headers=headers)
        assert (await client.get(f"{SESSIONS}/{s['id']}/qr", headers=headers)).status_code == 200

    async def test_only_while_active(self, client, world) -> None:
        s, headers = await live_session(client, world, end=True)
        resp = await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=headers)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "check_in_not_open"

    async def test_other_professor_gets_404(self, client, world) -> None:
        s, _ = await live_session(client, world)
        _, intruder = world.professor()
        resp = await client.post(f"{SESSIONS}/{s['id']}/stop-check-in", headers=intruder)
        assert resp.status_code == 404

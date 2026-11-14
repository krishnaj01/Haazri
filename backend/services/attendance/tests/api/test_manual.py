"""Professors add attendance by roll number: CONFIRMED directly, any lecture state."""

import csv
import io
import json
import uuid

import pytest
from sqlalchemy import select

from app.models import Attendance, AttendanceEvent, AttendanceSource, AttendanceStatus
from common.audit import AuditEvent
from common.security.rbac import Role
from tests.conftest import scan, user


def manual_url(session_id: uuid.UUID) -> str:
    return f"/api/v1/attendance/sessions/{session_id}/manual"


@pytest.fixture
def lecture(sessions, academic):  # type: ignore[no-untyped-def]
    """A lecture owned by a professor, with two enrolled students (R1, R2) and one outsider (R9)."""
    prof_id, prof = user(Role.PROFESSOR)
    s = sessions.add(professor_id=prof_id)
    enrolled = {uuid.uuid4(), uuid.uuid4()}
    academic.enrolled[s.offering_id] = enrolled
    a, b = sorted(enrolled)
    outsider = uuid.uuid4()
    academic.rolls.update({"R1": a, "R2": b, "R9": outsider})
    return s, prof_id, prof, a, b, outsider


async def record_for(db, student_id, session_id) -> Attendance:  # type: ignore[no-untyped-def]
    return await db.scalar(
        select(Attendance)
        .where(Attendance.student_id == student_id, Attendance.lecture_session_id == session_id)
        .execution_options(populate_existing=True)
    )


class TestManualMark:
    async def test_marks_new_record_confirmed(self, client, lecture, db, auth) -> None:
        s, prof_id, prof, a, _, _ = lecture
        resp = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["r1"]})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["results"][0]["roll_no"] == "R1"
        assert body["results"][0]["outcome"] == "marked"
        assert body["counts"] == {"temporary": 0, "confirmed": 1, "expired": 0}
        rec = await record_for(db, a, s.id)
        assert rec.status == AttendanceStatus.CONFIRMED and rec.source == AttendanceSource.MANUAL
        assert rec.marked_by == prof_id and rec.confirmed_at is not None
        assert rec.credential_id is None and rec.start_scanned_at is None
        assert rec.offering_id == s.offering_id
        events = (await db.scalars(select(AttendanceEvent.event_type))).all()
        assert events == ["ATTENDANCE_MARKED_MANUALLY"]
        audit = (
            await db.scalars(
                select(AuditEvent).where(AuditEvent.event_type == "ATTENDANCE_MARKED_MANUALLY")
            )
        ).all()
        assert len(audit) == 1 and audit[0].actor_id == prof_id
        assert audit[0].meta["roll_no"] == "R1" and audit[0].meta["student_id"] == str(a)

    async def test_publishes_counts_to_projector(self, client, lecture, redis) -> None:
        s, _, prof, *_ = lecture
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"session:{s.id}")
        await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1", "R2"]})
        msgs = []
        for _ in range(5):
            m = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.05)
            if m:
                msgs.append(json.loads(m["data"]))
        assert msgs == [{"type": "counts", "temporary": 0, "confirmed": 2, "expired": 0}]

    async def test_confirms_a_checked_in_student(self, client, lecture, db, academic) -> None:
        s, prof_id, prof, a, _, _ = lecture
        _, student = user()
        # check in by scan (TEMPORARY), as student `a`
        from tests.conftest import bearer, make_token

        student = bearer(make_token(user_id=a, role=Role.STUDENT))
        assert (await scan(client, student, s)).json()["outcome"] == "marked"
        resp = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        assert resp.json()["results"][0]["outcome"] == "confirmed"
        rec = await record_for(db, a, s.id)
        assert rec.status == AttendanceStatus.CONFIRMED and rec.source == AttendanceSource.SCAN
        assert rec.marked_by == prof_id and rec.start_scanned_at is not None

    async def test_confirms_an_expired_student(self, client, lecture, db) -> None:
        s, _, prof, a, _, _ = lecture
        from tests.conftest import bearer, make_token

        await scan(client, bearer(make_token(user_id=a, role=Role.STUDENT)), s)
        rec = await record_for(db, a, s.id)
        rec.status = AttendanceStatus.EXPIRED
        await db.commit()
        resp = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        assert resp.json()["results"][0]["outcome"] == "confirmed"
        rec = await record_for(db, a, s.id)
        assert rec.status == AttendanceStatus.CONFIRMED and rec.expired_at is None

    async def test_already_confirmed_is_not_audited_twice(self, client, lecture, db) -> None:
        s, _, prof, *_ = lecture
        await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        again = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        assert again.json()["results"][0]["outcome"] == "already_confirmed"
        audit = (
            await db.scalars(
                select(AuditEvent).where(AuditEvent.event_type == "ATTENDANCE_MARKED_MANUALLY")
            )
        ).all()
        assert len(audit) == 1

    async def test_mixed_batch_outcomes_in_input_order(self, client, lecture, auth) -> None:
        s, _, prof, a, _, _ = lecture
        auth.names[a] = {"id": str(a), "name": "Asha", "email": "asha@iitbhilai.ac.in"}
        resp = await client.post(
            manual_url(s.id),
            headers=prof,
            json={"roll_nos": [" r1 ", "nope", "R9", "R1", "", "R2"]},
        )
        results = resp.json()["results"]
        assert [(r["roll_no"], r["outcome"]) for r in results] == [
            ("R1", "marked"),
            ("NOPE", "not_found"),
            ("R9", "not_enrolled"),
            ("R2", "marked"),
        ]
        assert results[0]["student"]["name"] == "Asha"
        assert results[1]["student"] is None

    async def test_open_to_all_accepts_any_student(self, client, lecture, sessions) -> None:
        s, _, prof, *_ = lecture
        sessions.sessions[s.id].open_to_all = True
        resp = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R9"]})
        assert resp.json()["results"][0]["outcome"] == "marked"

    @pytest.mark.parametrize("status", ["CREATED", "ACTIVE", "FINAL_VERIFICATION", "CLOSED"])
    async def test_any_lecture_state(self, client, lecture, sessions, status) -> None:
        s, _, prof, *_ = lecture
        sessions.sessions[s.id].status = status
        resp = await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        assert resp.status_code == 200 and resp.json()["results"][0]["outcome"] == "marked"

    async def test_manual_rows_in_roster_and_csv(self, client, lecture) -> None:
        s, _, prof, *_ = lecture
        await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
        roster = (await client.get(f"/api/v1/attendance/sessions/{s.id}", headers=prof)).json()
        assert roster["records"][0]["source"] == "MANUAL"
        assert roster["records"][0]["start_scanned_at"] is None
        assert roster["records"][0]["marked_by"]
        text = (
            await client.get(f"/api/v1/attendance/sessions/{s.id}/export.csv", headers=prof)
        ).text
        rows = list(csv.DictReader(io.StringIO(text)))
        manual = [r for r in rows if r["status"] == "CONFIRMED"]
        assert manual[0]["source"] == "MANUAL" and manual[0]["start_scanned_at"] == ""


class TestManualAccess:
    async def test_other_professor_gets_404(self, client, lecture) -> None:
        s, *_ = lecture
        _, other = user(Role.PROFESSOR)
        resp = await client.post(manual_url(s.id), headers=other, json={"roll_nos": ["R1"]})
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "session_not_found"

    async def test_unknown_lecture_404(self, client) -> None:
        _, prof = user(Role.PROFESSOR)
        resp = await client.post(manual_url(uuid.uuid4()), headers=prof, json={"roll_nos": ["R1"]})
        assert resp.status_code == 404

    @pytest.mark.parametrize("role", [Role.ADMIN, Role.STUDENT])
    async def test_admins_and_students_forbidden(self, client, lecture, role) -> None:
        s, *_ = lecture
        _, headers = user(role)
        resp = await client.post(manual_url(s.id), headers=headers, json={"roll_nos": ["R1"]})
        assert resp.status_code == 403

    async def test_requires_auth(self, client, lecture) -> None:
        s, *_ = lecture
        assert (await client.post(manual_url(s.id), json={"roll_nos": ["R1"]})).status_code == 401

    @pytest.mark.parametrize("body", [{}, {"roll_nos": []}, {"roll_nos": ["x"] * 201}])
    async def test_validation(self, client, lecture, body) -> None:
        s, _, prof, *_ = lecture
        assert (await client.post(manual_url(s.id), headers=prof, json=body)).status_code == 422


async def test_manual_counts_as_present_but_not_as_a_check_in(
    client, lecture, sessions, academic
) -> None:
    s, prof_id, prof, *_ = lecture
    sessions.sessions[s.id].status = "CLOSED"
    academic.professors[s.offering_id] = [prof_id]
    await client.post(manual_url(s.id), headers=prof, json={"roll_nos": ["R1"]})
    resp = await client.get(f"/api/v1/attendance/stats/offerings/{s.offering_id}", headers=prof)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["lectures"][0]["present"] == 1
    assert sum(b["count"] for b in body["checkin_minutes"]) == 0

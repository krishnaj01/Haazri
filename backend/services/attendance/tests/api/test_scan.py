import asyncio
import json
import uuid

import pytest
from sqlalchemy import func, select

from app.models import Attendance, AttendanceEvent, AttendanceStatus
from common.audit import AuditEvent
from common.internal import UpstreamError
from common.security.rbac import Role, UserStatus
from common.time import now_ms
from tests.conftest import scan, user

OPTIONS = "/api/v1/attendance/scan/options"
VERIFY = "/api/v1/attendance/scan/verify"


async def record_for(db, student_id, session_id) -> Attendance | None:  # type: ignore[no-untyped-def]
    return await db.scalar(
        select(Attendance)
        .where(Attendance.student_id == student_id, Attendance.lecture_session_id == session_id)
        .execution_options(populate_existing=True)
    )


async def audit_types(db) -> list[str]:  # type: ignore[no-untyped-def]
    return list((await db.scalars(select(AuditEvent.event_type).order_by(AuditEvent.ts))).all())


class TestStartPhase:
    async def test_options_returns_challenge_and_stores_scan_times(
        self, client, sessions, redis
    ) -> None:
        s = sessions.add()
        sid, headers = user()
        scanned = now_ms() - 3000
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": scanned}
        )
        assert resp.status_code == 200
        body = resp.json()
        assert (
            body["outcome"] == "challenge" and body["phase"] == "START" and body["expires_in"] == 60
        )
        assert body["options"]["userVerification"] == "required"
        stored = json.loads(await redis.get(f"wa:scan:{sid}:{s.id}:START"))
        assert stored["scanned_at"] == scanned and stored["received_at"] >= scanned
        # The scan time and server receive time were handed to session-service for judging.
        assert (
            sessions.calls[0]["scanned_at"] == scanned
            and sessions.calls[0]["received_at"] == stored["received_at"]
        )

    async def test_full_start_creates_temporary(self, client, sessions, db, redis) -> None:
        s = sessions.add()
        sid, headers = user()
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"session:{s.id}")
        scanned = now_ms() - 1500
        resp = await scan(client, headers, s, scanned_at=scanned)
        assert resp.status_code == 200, resp.text
        assert resp.json()["outcome"] == "marked" and resp.json()["record"]["status"] == "TEMPORARY"

        rec = await record_for(db, sid, s.id)
        assert rec.status == AttendanceStatus.TEMPORARY and rec.offering_id == s.offering_id
        assert int(rec.start_scanned_at.timestamp() * 1000) == scanned
        assert rec.start_received_at >= rec.start_scanned_at
        events = (await db.scalars(select(AttendanceEvent.event_type))).all()
        assert events == ["START_ATTENDANCE_ACCEPTED"]
        assert "START_ATTENDANCE_ACCEPTED" in await audit_types(db)

        msgs = []
        for _ in range(5):
            m = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.05)
            if m:
                msgs.append(json.loads(m["data"]))
        assert msgs == [{"type": "counts", "temporary": 1, "confirmed": 0, "expired": 0}]

    async def test_whole_class_shares_one_qr(self, client, sessions, db) -> None:
        s = sessions.add()
        token = s.token
        for _ in range(25):
            _, headers = user()
            opts = await client.post(
                OPTIONS, headers=headers, json={"qr_token": token, "scanned_at": now_ms()}
            )
            body = opts.json()
            resp = await client.post(
                VERIFY,
                headers=headers,
                json={
                    "session_id": body["session_id"],
                    "phase": "START",
                    "assertion": {"challenge": body["options"]["challenge"]},
                },
            )
            assert resp.json()["outcome"] == "marked"
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 25

    async def test_repeat_start_is_idempotent(self, client, sessions, db) -> None:
        s = sessions.add()
        _, headers = user()
        await scan(client, headers, s)
        again = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
        )
        assert again.json()["outcome"] == "already_marked" and again.json()["options"] is None
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 1

    async def test_racing_starts_create_one_row(self, client, sessions, db) -> None:
        s = sessions.add()
        _, headers = user()
        o1 = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        # A second tab can't get a second challenge for the same phase (key is overwritten).
        o2 = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        stale = await client.post(
            VERIFY,
            headers=headers,
            json={
                "session_id": str(s.id),
                "phase": "START",
                "assertion": {"challenge": o1["options"]["challenge"]},
            },
        )
        assert stale.status_code == 403  # the first challenge was superseded
        ok = await client.post(
            VERIFY,
            headers=headers,
            json={
                "session_id": str(s.id),
                "phase": "START",
                "assertion": {"challenge": o2["options"]["challenge"]},
            },
        )
        assert ok.status_code == 400  # ...and the failed attempt consumed the pending challenge
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 0
        assert (await scan(client, headers, s)).json()["outcome"] == "marked"


class TestRejections:
    @pytest.mark.parametrize(
        ("code", "status"),
        [
            ("qr_expired_at_scan", 409),
            ("scan_outside_session_window", 409),
            ("scan_too_old", 409),
            ("scan_time_in_future", 400),
            ("qr_invalid_signature", 400),
            ("session_finalized", 409),
        ],
    )
    async def test_invalid_qr_is_rejected_and_audited(
        self, client, sessions, db, redis, code, status
    ) -> None:
        s = sessions.add()
        sid, headers = user()
        sessions.fail_with = UpstreamError("no", code=code, status_code=status)
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
        )
        assert resp.status_code == status and resp.json()["error"]["code"] == code
        assert await redis.get(f"wa:scan:{sid}:{s.id}:START") is None
        assert await audit_types(db) == ["SCAN_REJECTED"]
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 0

    async def test_malformed_qr(self, client) -> None:
        _, headers = user()
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": "not-a-real-token", "scanned_at": now_ms()}
        )
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "qr_malformed"

    @pytest.mark.parametrize(
        "body",
        [{"qr_token": "short", "scanned_at": 1}, {"qr_token": "x" * 20, "scanned_at": 0}, {}],
    )
    async def test_request_validation(self, client, body) -> None:
        _, headers = user()
        assert (await client.post(OPTIONS, headers=headers, json=body)).status_code == 422

    async def test_no_registered_device(self, client, sessions, auth, db) -> None:
        s = sessions.add()
        _, headers = user()
        auth.fail_with = UpstreamError("no device", code="no_active_device", status_code=403)
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
        )
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "no_active_device"

    @pytest.mark.parametrize(
        "code", ["credential_revoked", "credential_mismatch", "clone_suspected", "webauthn_invalid"]
    )
    async def test_assertion_failures_do_not_mutate(self, client, sessions, auth, db, code) -> None:
        s = sessions.add()
        _, headers = user()
        opts = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        auth.fail_with = UpstreamError("bad", code=code, status_code=403)
        resp = await client.post(
            VERIFY,
            headers=headers,
            json={
                "session_id": opts["session_id"],
                "phase": "START",
                "assertion": {"challenge": opts["options"]["challenge"]},
            },
        )
        assert resp.status_code == 403 and resp.json()["error"]["code"] == code
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 0
        assert "SCAN_REJECTED" in await audit_types(db)

    async def test_wrong_assertion_challenge(self, client, sessions, db) -> None:
        s = sessions.add()
        _, headers = user()
        resp = await scan(client, headers, s, assertion={"challenge": "forged"})
        assert resp.status_code == 403
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 0

    async def test_verify_without_options(self, client, sessions) -> None:
        s = sessions.add()
        _, headers = user()
        resp = await client.post(
            VERIFY,
            headers=headers,
            json={"session_id": str(s.id), "phase": "START", "assertion": {}},
        )
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "challenge_expired"

    async def test_challenge_is_single_use(self, client, sessions, db) -> None:
        s = sessions.add()
        _, headers = user()
        opts = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        payload = {
            "session_id": opts["session_id"],
            "phase": "START",
            "assertion": {"challenge": opts["options"]["challenge"]},
        }
        assert (await client.post(VERIFY, headers=headers, json=payload)).json()[
            "outcome"
        ] == "marked"
        replay = await client.post(VERIFY, headers=headers, json=payload)
        assert replay.json()["error"]["code"] == "challenge_expired"

    async def test_challenge_bound_to_student(self, client, sessions) -> None:
        """Bob cannot finish Alice's ceremony (the key includes the authenticated student)."""
        s = sessions.add()
        _, alice = user()
        _, bob = user()
        opts = (
            await client.post(
                OPTIONS, headers=alice, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        resp = await client.post(
            VERIFY,
            headers=bob,
            json={
                "session_id": opts["session_id"],
                "phase": "START",
                "assertion": {"challenge": opts["options"]["challenge"]},
            },
        )
        assert resp.json()["error"]["code"] == "challenge_expired"

    async def test_challenge_bound_to_session_and_phase(self, client, sessions) -> None:
        s, other = sessions.add(), sessions.add()
        _, headers = user()
        opts = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        assertion = {"challenge": opts["options"]["challenge"]}
        for sid, phase in ((str(other.id), "START"), (str(s.id), "FINAL")):
            resp = await client.post(
                VERIFY,
                headers=headers,
                json={"session_id": sid, "phase": phase, "assertion": assertion},
            )
            assert resp.json()["error"]["code"] == "challenge_expired"

    async def test_revalidation_at_verify(self, client, sessions, db) -> None:
        """If the QR no longer validates at scan time when verifying, nothing is written."""
        s = sessions.add()
        _, headers = user()
        sessions.fail_on_call = 2
        sessions.fail_with = UpstreamError("late", code="session_finalized", status_code=409)
        resp = await scan(client, headers, s)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "session_finalized"
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 0
        assert sessions.calls[0]["scanned_at"] == sessions.calls[1]["scanned_at"]

    async def test_redis_down_fails_closed(self, client, sessions, app) -> None:
        import fakeredis

        server = fakeredis.FakeServer()
        server.connected = False
        app.state.redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
        s = sessions.add()
        _, headers = user()
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
        )
        assert resp.status_code == 503 and resp.json()["error"]["code"] == "cache_unavailable"
        resp = await client.post(
            VERIFY,
            headers=headers,
            json={"session_id": str(s.id), "phase": "START", "assertion": {}},
        )
        assert resp.status_code == 503

    @pytest.mark.parametrize(
        ("role", "status"),
        [
            (Role.PROFESSOR, UserStatus.ACTIVE),
            (Role.ADMIN, UserStatus.ACTIVE),
            (Role.STUDENT, UserStatus.SUSPENDED),
            (Role.STUDENT, UserStatus.ONBOARDING),
        ],
    )
    async def test_only_active_students_scan(self, client, sessions, role, status) -> None:
        s = sessions.add()
        _, headers = user(role, status)
        resp = await client.post(
            OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
        )
        assert resp.status_code == 403

    async def test_requires_auth(self, client) -> None:
        assert (
            await client.post(OPTIONS, json={"qr_token": "x" * 20, "scanned_at": 1})
        ).status_code == 401


class TestFinalPhase:
    async def _start(self, client, sessions, headers):  # type: ignore[no-untyped-def]
        s = sessions.add()
        assert (await scan(client, headers, s)).json()["outcome"] == "marked"
        s.phase, s.status = "FINAL", "FINAL_VERIFICATION"
        return s

    async def test_start_then_final_confirms_same_record(self, client, sessions, db) -> None:
        sid, headers = user()
        s = await self._start(client, sessions, headers)
        first = await record_for(db, sid, s.id)
        resp = await scan(client, headers, s)
        assert resp.status_code == 200 and resp.json()["outcome"] == "confirmed"
        rec = await record_for(db, sid, s.id)
        assert rec.id == first.id and rec.status == AttendanceStatus.CONFIRMED
        assert rec.confirmed_at and rec.final_scanned_at and rec.final_token_hash
        events = (
            await db.scalars(select(AttendanceEvent.event_type).order_by(AttendanceEvent.timestamp))
        ).all()
        assert events == ["START_ATTENDANCE_ACCEPTED", "ATTENDANCE_CONFIRMED"]

    async def test_final_without_start(self, client, sessions, db) -> None:
        s = sessions.add()
        s.phase = "FINAL"
        _, headers = user()
        resp = await scan(client, headers, s)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "no_temporary_record"
        assert "SCAN_REJECTED" in await audit_types(db)

    async def test_final_twice(self, client, sessions) -> None:
        _, headers = user()
        s = await self._start(client, sessions, headers)
        await scan(client, headers, s)
        again = await scan(client, headers, s)
        assert (
            again.json()["outcome"] == "already_confirmed"
            and again.json()["record"]["status"] == "CONFIRMED"
        )

    async def test_final_on_expired_record(self, client, sessions, db) -> None:
        sid, headers = user()
        s = await self._start(client, sessions, headers)
        rec = await record_for(db, sid, s.id)
        rec.status = AttendanceStatus.EXPIRED
        await db.commit()
        resp = await scan(client, headers, s)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "attendance_expired"

    async def test_record_expires_between_options_and_verify(self, client, sessions, db) -> None:
        sid, headers = user()
        s = await self._start(client, sessions, headers)
        opts = (
            await client.post(
                OPTIONS, headers=headers, json={"qr_token": s.token, "scanned_at": now_ms()}
            )
        ).json()
        rec = await record_for(db, sid, s.id)
        rec.status = AttendanceStatus.EXPIRED
        await db.commit()
        resp = await client.post(
            VERIFY,
            headers=headers,
            json={
                "session_id": opts["session_id"],
                "phase": "FINAL",
                "assertion": {"challenge": opts["options"]["challenge"]},
            },
        )
        assert resp.json()["error"]["code"] == "attendance_expired"

    async def test_concurrent_finalize_transitions_once(self, app, sessions, db, engine) -> None:
        """PDF §13: ten concurrent finalisations -> exactly one transition and one event."""
        from sqlalchemy.ext.asyncio import AsyncSession

        from app.services.scan_service import ScanService
        from common.security.deps import CurrentUser

        sid, _headers = user()
        s = sessions.add()
        actor = CurrentUser(
            id=sid, email="s@iitbhilai.ac.in", role=Role.STUDENT, status=UserStatus.ACTIVE
        )
        async with AsyncSession(engine, expire_on_commit=False) as setup:
            svc = ScanService(
                setup, app.state.redis, app.state.settings, app.state.auth_client, sessions
            )
            pending = {
                "offering_id": str(s.offering_id),
                "qr_fingerprint": "a" * 64,
                "scanned_at": now_ms(),
                "received_at": now_ms(),
                "challenge": "c",
            }
            await svc._mark_start(actor, s.id, pending, {"credential_id": str(uuid.uuid4())}, None)

        async def finalize() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                svc = ScanService(
                    session, app.state.redis, app.state.settings, app.state.auth_client, sessions
                )
                _, outcome = await svc._confirm_final(
                    actor, s.id, pending, {"credential_id": str(uuid.uuid4())}, None
                )
                return outcome.value

        outcomes = await asyncio.gather(*(finalize() for _ in range(10)))
        assert sorted(outcomes) == ["already_confirmed"] * 9 + ["confirmed"]
        confirmed = await db.scalar(
            select(func.count())
            .select_from(AttendanceEvent)
            .where(AttendanceEvent.event_type == "ATTENDANCE_CONFIRMED")
        )
        assert confirmed == 1

    async def test_concurrent_start_inserts_once(self, app, sessions, db, engine) -> None:
        from sqlalchemy.ext.asyncio import AsyncSession

        from app.services.scan_service import ScanService
        from common.security.deps import CurrentUser

        sid, _ = user()
        s = sessions.add()
        actor = CurrentUser(
            id=sid, email="s@iitbhilai.ac.in", role=Role.STUDENT, status=UserStatus.ACTIVE
        )
        pending = {
            "offering_id": str(s.offering_id),
            "qr_fingerprint": "a" * 64,
            "scanned_at": now_ms(),
            "received_at": now_ms(),
            "challenge": "c",
        }

        async def start() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                svc = ScanService(
                    session, app.state.redis, app.state.settings, app.state.auth_client, sessions
                )
                _, outcome = await svc._mark_start(
                    actor, s.id, pending, {"credential_id": str(uuid.uuid4())}, None
                )
                return outcome.value

        outcomes = await asyncio.gather(*(start() for _ in range(10)))
        assert sorted(outcomes) == ["already_marked"] * 9 + ["marked"]
        assert await db.scalar(select(func.count()).select_from(Attendance)) == 1

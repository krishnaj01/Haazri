"""Shared-QR validation judged at the client's scan time (plan §3.5)."""

import base64
import json
import uuid
from datetime import timedelta

import pytest

from app.models import LectureSession
from app.services.qr import QRCodec, QRPhase, SecretBox
from common.time import now_ms, to_ms, utcnow
from tests.conftest import QR_KEY, live_session

VALIDATE = "/internal/qr/validate"
SEC = 1000


async def token_at(
    db, session_id: str, phase: QRPhase, at_ms: int, settings
) -> tuple[str, int, int]:  # type: ignore[no-untyped-def]
    row = await db.get(LectureSession, uuid.UUID(session_id), populate_existing=True)
    token, p = QRCodec(settings.qr_rotation_seconds).issue(
        secret=SecretBox(QR_KEY).open(row.qr_secret),
        session_id=session_id,
        phase=phase,
        now_ms=at_ms,
    )
    return token, p.issued_at_ms, p.expires_at_ms


async def validate(client, internal, token, scanned_at, received_at=None, student=None):  # type: ignore[no-untyped-def]
    return await client.post(
        VALIDATE,
        headers=internal,
        json={
            "token": token,
            "student_id": str(student or uuid.uuid4()),
            "scanned_at": scanned_at,
            "received_at": received_at if received_at is not None else scanned_at + 500,
        },
    )


async def set_times(db, session_id: str, **times) -> None:  # type: ignore[no-untyped-def]
    row = await db.get(LectureSession, uuid.UUID(session_id), populate_existing=True)
    for k, v in times.items():
        setattr(row, k, v)
    await db.commit()


class TestStartPhase:
    async def test_valid_scan(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _iat, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        resp = await validate(client, internal, token, now)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert (
            body["session_id"] == s["id"]
            and body["phase"] == "START"
            and len(body["qr_fingerprint"]) == 64
        )

    async def test_many_students_share_one_qr(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        for _ in range(50):
            assert (await validate(client, internal, token, now)).status_code == 200

    async def test_qr_expired_by_processing_time_but_scanned_in_time(
        self, client, world, db, internal, settings
    ) -> None:
        """The core rule: judged at scanned_at, so slow biometrics don't lose the scan."""
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, exp = await token_at(db, s["id"], QRPhase.START, now, settings)
        received = exp + 20 * SEC  # QR rotated 3 times since; still within MAX_SCAN_LAG of scan
        resp = await validate(client, internal, token, scanned_at=exp - 100, received_at=received)
        assert resp.status_code == 200

    async def test_grace_period_after_exp(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        token, _, exp = await token_at(db, s["id"], QRPhase.START, now_ms(), settings)
        ok = await validate(client, internal, token, exp + settings.qr_grace_seconds * SEC)
        late = await validate(client, internal, token, exp + settings.qr_grace_seconds * SEC + 1)
        assert ok.status_code == 200
        assert late.status_code == 409 and late.json()["error"]["code"] == "qr_expired_at_scan"

    async def test_scan_before_qr_existed(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        token, iat, _ = await token_at(db, s["id"], QRPhase.START, now_ms() + 30 * SEC, settings)
        resp = await validate(client, internal, token, scanned_at=iat - 1, received_at=iat)
        assert resp.json()["error"]["code"] == "qr_expired_at_scan"

    async def test_start_scan_after_end_rejected(
        self, client, world, db, internal, settings
    ) -> None:
        s, _headers = await live_session(client, world, end=True)
        ended = to_ms((await db.get(LectureSession, uuid.UUID(s["id"]))).ended_at)
        token, _, _ = await token_at(db, s["id"], QRPhase.START, ended + 10, settings)
        resp = await validate(client, internal, token, ended + 10)
        assert (
            resp.status_code == 409
            and resp.json()["error"]["code"] == "scan_outside_session_window"
        )

    async def test_start_scanned_before_end_verified_after_end(
        self, client, world, db, internal, settings
    ) -> None:
        s, _ = await live_session(client, world, end=True)
        row = await db.get(LectureSession, uuid.UUID(s["id"]))
        await set_times(db, s["id"], started_at=row.ended_at - timedelta(minutes=50))
        ended = to_ms(row.ended_at)
        token, _, _ = await token_at(db, s["id"], QRPhase.START, ended - 2 * SEC, settings)
        resp = await validate(
            client, internal, token, scanned_at=ended - 2 * SEC, received_at=ended + 10 * SEC
        )
        assert resp.status_code == 200 and resp.json()["phase"] == "START"

    async def test_scan_before_start(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        started = to_ms((await db.get(LectureSession, uuid.UUID(s["id"]))).started_at)
        token, _, _ = await token_at(db, s["id"], QRPhase.START, started - 20 * SEC, settings)
        resp = await validate(client, internal, token, started - 20 * SEC)
        assert resp.json()["error"]["code"] == "scan_outside_session_window"

    async def test_never_started_session(self, client, world, db, internal, settings) -> None:
        prof, headers = world.professor()
        course = await world.course(prof)
        s = (
            await client.post(
                "/api/v1/sessions", headers=headers, json={"offering_id": str(course.id)}
            )
        ).json()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now_ms(), settings)
        resp = await validate(client, internal, token, now_ms())
        assert resp.json()["error"]["code"] == "scan_outside_session_window"


class TestFinalPhase:
    async def test_valid_final_scan(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world, end=True)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, now, settings)
        resp = await validate(client, internal, token, now)
        assert resp.status_code == 200 and resp.json()["phase"] == "FINAL"

    async def test_final_qr_before_end(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, now_ms(), settings)
        resp = await validate(client, internal, token, now_ms())
        assert resp.json()["error"]["code"] == "scan_outside_session_window"

    async def test_final_scanned_before_close_verified_after(
        self, client, world, db, internal, settings
    ) -> None:
        s, headers = await live_session(client, world, end=True)
        scan = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, scan, settings)
        await client.post(f"/api/v1/sessions/{s['id']}/close", headers=headers)
        await set_times(db, s["id"], closed_at=utcnow() + timedelta(milliseconds=1))
        resp = await validate(client, internal, token, scanned_at=scan, received_at=scan + 15 * SEC)
        assert resp.status_code == 200

    async def test_final_scan_after_close(self, client, world, db, internal, settings) -> None:
        s, headers = await live_session(client, world, end=True)
        await client.post(f"/api/v1/sessions/{s['id']}/close", headers=headers)
        closed = to_ms(
            (await db.get(LectureSession, uuid.UUID(s["id"]), populate_existing=True)).closed_at
        )
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, closed + 5, settings)
        resp = await validate(client, internal, token, closed + 5)
        assert resp.json()["error"]["code"] == "scan_outside_session_window"

    async def test_finalized_session_rejects_everything(
        self, client, world, db, internal, settings
    ) -> None:
        s, _headers = await live_session(client, world, end=True)
        scan = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, scan, settings)
        await set_times(db, s["id"], attendance_finalized_at=utcnow())
        resp = await validate(client, internal, token, scan)
        assert resp.json()["error"]["code"] == "session_finalized"


class TestAntiForgery:
    async def test_future_scan_time(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        resp = await validate(
            client,
            internal,
            token,
            scanned_at=now + (settings.clock_skew_seconds + 1) * SEC,
            received_at=now,
        )
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "scan_time_in_future"

    async def test_small_clock_skew_tolerated(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now + 2 * SEC, settings)
        resp = await validate(client, internal, token, scanned_at=now + 2 * SEC, received_at=now)
        assert resp.status_code == 200

    async def test_scan_too_old(self, client, world, db, internal, settings) -> None:
        """A screenshot's backdated scan time cannot be older than MAX_SCAN_LAG."""
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        resp = await validate(
            client,
            internal,
            token,
            scanned_at=now,
            received_at=now + (settings.max_scan_lag_seconds + 1) * SEC,
        )
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "scan_too_old"


class TestTampering:
    async def test_bad_signature(self, client, world, db, internal, settings) -> None:
        s, _ = await live_session(client, world)
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now_ms(), settings)
        body, sig = token.split(".")
        forged = body + "." + ("A" if sig[0] != "A" else "B") + sig[1:]
        resp = await validate(client, internal, forged, now_ms())
        assert resp.json()["error"]["code"] == "qr_invalid_signature"

    @pytest.mark.parametrize("field", ["ph", "b", "iat", "exp"])
    async def test_payload_tampering(self, client, world, db, internal, settings, field) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        body, sig = token.split(".")
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        data[field] = "FINAL" if field == "ph" else data[field] + 6000
        forged = (
            base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode() + "." + sig
        )
        resp = await validate(client, internal, forged, now)
        assert resp.json()["error"]["code"] == "qr_invalid_signature"

    async def test_token_from_other_session(self, client, world, db, internal, settings) -> None:
        """Re-labelling one lecture's QR with another lecture's id fails (secrets differ)."""
        a, _ = await live_session(client, world)
        b, _ = await live_session(client, world)
        token, _, _ = await token_at(db, a["id"], QRPhase.START, now_ms(), settings)
        body, sig = token.split(".")
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        data["sid"] = b["id"]
        forged = (
            base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode() + "." + sig
        )
        assert (await validate(client, internal, forged, now_ms())).json()["error"][
            "code"
        ] == "qr_invalid_signature"

    @pytest.mark.parametrize("token", ["", "garbage", "a.b", "e30.AAAA", "eyJzaWQiOiJ4In0.AAAA"])
    async def test_malformed(self, client, internal, token) -> None:
        resp = await validate(client, internal, token, now_ms())
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "qr_malformed"

    async def test_unknown_session(self, client, internal, settings) -> None:
        token, _ = QRCodec(settings.qr_rotation_seconds).issue(
            secret="x", session_id=str(uuid.uuid4()), phase=QRPhase.START, now_ms=now_ms()
        )
        resp = await validate(client, internal, token, now_ms())
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "session_not_found"


async def test_internal_guard(client) -> None:
    resp = await client.post(
        VALIDATE,
        json={"token": "x", "student_id": str(uuid.uuid4()), "scanned_at": 1, "received_at": 1},
    )
    assert resp.status_code == 403


async def test_internal_session_lookup(client, world, internal) -> None:
    s, _ = await live_session(client, world)
    one = await client.get(f"/internal/sessions/{s['id']}", headers=internal)
    assert one.json()["course_code"] == s["course_code"]
    many = await client.post(
        "/internal/sessions/lookup", headers=internal, json={"ids": [s["id"], str(uuid.uuid4())]}
    )
    assert [x["id"] for x in many.json()] == [s["id"]]
    assert (
        await client.post("/internal/sessions/lookup", headers=internal, json={"ids": []})
    ).json() == []


async def test_internal_offering_stats_and_count(client, world, internal) -> None:
    done, headers = await live_session(client, world, end=True)
    await client.post(f"/api/v1/sessions/{done['id']}/close", headers=headers)
    await client.post(
        "/api/v1/sessions", headers=headers, json={"offering_id": done["offering_id"]}
    )
    empty = str(uuid.uuid4())
    resp = await client.post(
        "/internal/offerings/stats",
        headers=internal,
        json={"offering_ids": [done["offering_id"], empty]},
    )
    assert {s["offering_id"]: s["lectures_held"] for s in resp.json()} == {
        done["offering_id"]: 1,
        empty: 0,
    }
    count = await client.get(
        f"/internal/offerings/{done['offering_id']}/lecture-count", headers=internal
    )
    assert count.json() == {"count": 2}


async def test_internal_held_lectures(client, world, internal, db) -> None:
    done, headers = await live_session(client, world, end=True)
    await client.post(f"/api/v1/sessions/{done['id']}/close", headers=headers)
    await client.post(  # a draft lecture is never "held"
        "/api/v1/sessions", headers=headers, json={"offering_id": done["offering_id"]}
    )

    async def held(**body):  # type: ignore[no-untyped-def]
        resp = await client.post("/internal/lectures/held", headers=internal, json=body)
        assert resp.status_code == 200, resp.text
        return [x["id"] for x in resp.json()]

    assert await held(offering_ids=[done["offering_id"]]) == [done["id"]]
    assert await held() == [done["id"]]
    assert await held(offering_ids=[str(uuid.uuid4())]) == []
    assert await held(professor_id=done["professor_id"]) == [done["id"]]
    assert await held(professor_id=str(uuid.uuid4())) == []
    assert await held(since="2999-01-01T00:00:00Z") == []
    assert (await client.post("/internal/lectures/held", json={})).status_code == 403


class TestEnrollment:
    async def test_not_enrolled_rejected(  # type: ignore[no-untyped-def]
        self, client, world, db, internal, settings, fake_academic
    ):
        fake_academic.strict = True
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        resp = await validate(client, internal, token, now)
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "not_enrolled"
        student = uuid.uuid4()
        fake_academic.enrolled.add((uuid.UUID(s["offering_id"]), student))
        assert (await validate(client, internal, token, now, student=student)).status_code == 200

    async def test_open_to_all_skips_enrollment(  # type: ignore[no-untyped-def]
        self, client, world, db, internal, settings, fake_academic
    ):
        fake_academic.strict = True
        prof, headers = world.professor()
        course = await world.course(prof)
        s = (
            await client.post(
                "/api/v1/sessions",
                headers=headers,
                json={"offering_id": str(course.id), "open_to_all": True},
            )
        ).json()
        await client.post(f"/api/v1/sessions/{s['id']}/start", headers=headers)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        resp = await validate(client, internal, token, now)
        assert resp.status_code == 200 and resp.json()["offering_id"] == s["offering_id"]


class TestCheckInWindow:
    async def test_start_scan_after_check_in_closed(
        self, client, world, db, internal, settings
    ) -> None:
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        await set_times(db, s["id"], check_in_closes_at=utcnow() - timedelta(milliseconds=1))
        resp = await validate(client, internal, token, now + 100)
        assert resp.status_code == 409 and resp.json()["error"]["code"] == "check_in_closed"

    async def test_scan_before_close_still_counts(
        self, client, world, db, internal, settings
    ) -> None:
        """Judged at scanned_at: scanned just before the close, received just after."""
        s, _ = await live_session(client, world)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        await set_times(db, s["id"], check_in_closes_at=utcnow() + timedelta(milliseconds=300))
        resp = await validate(client, internal, token, now, received_at=now + 2 * SEC)
        assert resp.status_code == 200, resp.text

    async def test_reopened_check_in_accepts_scans(
        self, client, world, db, internal, settings
    ) -> None:
        s, headers = await live_session(client, world)
        await set_times(db, s["id"], check_in_closes_at=utcnow() - timedelta(seconds=5))
        await client.post(f"/api/v1/sessions/{s['id']}/reopen-check-in", headers=headers)
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.START, now, settings)
        assert (await validate(client, internal, token, now)).status_code == 200

    async def test_final_scan_unaffected_by_check_in_close(
        self, client, world, db, internal, settings
    ) -> None:
        s, _ = await live_session(client, world, end=True)
        await set_times(db, s["id"], check_in_closes_at=utcnow() - timedelta(minutes=1))
        now = now_ms()
        token, _, _ = await token_at(db, s["id"], QRPhase.FINAL, now, settings)
        assert (await validate(client, internal, token, now)).status_code == 200

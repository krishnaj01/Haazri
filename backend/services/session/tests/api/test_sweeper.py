import uuid
from datetime import timedelta

from sqlalchemy import select

from app.models import LectureSession, SessionStatus
from app.services.sweeper import LOCK_KEY, Sweeper
from common.audit import AuditEvent
from common.time import utcnow
from tests.conftest import live_session


async def _row(db, sid: str) -> LectureSession:  # type: ignore[no-untyped-def]
    return await db.get(LectureSession, uuid.UUID(sid), populate_existing=True)


async def test_closes_elapsed_final_windows(client, world, app, db) -> None:
    due, _ = await live_session(client, world, end=True)
    fresh, _ = await live_session(client, world, end=True)
    row = await _row(db, due["id"])
    window_end = utcnow() - timedelta(seconds=1)
    row.final_verification_expires_at = window_end
    await db.commit()

    result = await Sweeper(app).run_once()
    assert result["closed"] == 1
    row = await _row(db, due["id"])
    assert row.status == SessionStatus.CLOSED and row.closed_at == window_end
    assert (await _row(db, fresh["id"])).status == SessionStatus.FINAL_VERIFICATION
    actor_roles = (
        await db.scalars(
            select(AuditEvent.actor_role).where(AuditEvent.event_type == "SESSION_CLOSED")
        )
    ).all()
    assert actor_roles == ["SYSTEM"]


async def test_expiry_waits_for_grace_then_runs_once(
    client, world, app, db, fake_attendance, settings
) -> None:
    s, headers = await live_session(client, world, end=True)
    await client.post(f"/api/v1/sessions/{s['id']}/close", headers=headers)

    assert (await Sweeper(app).run_once())["expired"] == 0  # still inside the grace period
    row = await _row(db, s["id"])
    row.closed_at = utcnow() - timedelta(seconds=settings.expiry_grace_seconds + 1)
    await db.commit()

    assert (await Sweeper(app).run_once())["expired"] == 1
    assert fake_attendance.expired == [uuid.UUID(s["id"])]
    assert (await _row(db, s["id"])).attendance_finalized_at is not None
    assert (await Sweeper(app).run_once())["expired"] == 0  # idempotent: not called again


async def test_expiry_retried_after_failure(
    client, world, app, db, fake_attendance, settings
) -> None:
    s, headers = await live_session(client, world, end=True)
    await client.post(f"/api/v1/sessions/{s['id']}/close", headers=headers)
    row = await _row(db, s["id"])
    row.closed_at = utcnow() - timedelta(seconds=settings.expiry_grace_seconds + 1)
    await db.commit()

    fake_attendance.fail = True
    assert (await Sweeper(app).run_once())["expired"] == 0
    assert (await _row(db, s["id"])).attendance_finalized_at is None
    fake_attendance.fail = False
    assert (await Sweeper(app).run_once())["expired"] == 1


async def test_lock_prevents_parallel_sweeps(client, world, app, db, redis) -> None:
    s, _ = await live_session(client, world, end=True)
    row = await _row(db, s["id"])
    row.final_verification_expires_at = utcnow() - timedelta(seconds=1)
    await db.commit()
    await redis.set(LOCK_KEY, "another-replica", px=10_000)
    assert await Sweeper(app).run_once() == {"closed": 0, "expired": 0}
    assert (await _row(db, s["id"])).status == SessionStatus.FINAL_VERIFICATION

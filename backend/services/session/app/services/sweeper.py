"""Background housekeeping that runs on exactly one replica at a time (Redis lock).

1. FINAL_VERIFICATION lectures whose window elapsed  ->  CLOSED (closed_at = window end).
2. CLOSED lectures older than the expiry grace       ->  attendance-service expires
   leftover TEMPORARY rows; retried every tick until it succeeds (idempotent).
"""

import asyncio
from datetime import timedelta

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.repositories.sessions import SessionRepository
from app.services.clients import AttendanceGateway
from app.services.qr import SecretBox
from app.services.session_service import SessionService
from common.errors import AppError
from common.logging import get_logger
from common.redis import redis_lock
from common.time import utcnow

log = get_logger(__name__)
LOCK_KEY = "lock:session-sweeper"


class Sweeper:
    def __init__(self, app: FastAPI) -> None:
        self.app = app

    @property
    def settings(self) -> Settings:
        return self.app.state.settings  # type: ignore[no-any-return]

    async def run_once(self) -> dict[str, int]:
        closed = expired = 0
        async with redis_lock(
            self.app.state.redis, LOCK_KEY, ttl_ms=self.settings.sweeper_interval_seconds * 2000
        ) as got:
            if not got:
                return {"closed": 0, "expired": 0}
            db: AsyncSession
            async with self.app.state.db.sessionmaker() as db:
                closed = await self._close_elapsed(db)
            async with self.app.state.db.sessionmaker() as db:
                expired = await self._expire_attendance(db)
        return {"closed": closed, "expired": expired}

    async def _close_elapsed(self, db: AsyncSession) -> int:
        svc = SessionService(db, self.app.state.redis, self.settings, self._box())
        due = await SessionRepository(db).due_for_close(utcnow())
        for s in due:
            assert s.final_verification_expires_at is not None
            await svc.close_locked(
                s,
                None,
                "SYSTEM",
                closed_at=s.final_verification_expires_at,
                reason="final_window_elapsed",
            )
        return len(due)

    async def _expire_attendance(self, db: AsyncSession) -> int:
        attendance: AttendanceGateway = self.app.state.attendance_client
        cutoff = utcnow() - timedelta(seconds=self.settings.expiry_grace_seconds)
        done = 0
        for s in await SessionRepository(db).due_for_expiry(cutoff):
            try:
                await attendance.expire_session(s.id)
            except AppError as exc:
                log.warning("attendance_expiry_failed", session_id=str(s.id), error=exc.code)
                continue
            s.attendance_finalized_at = utcnow()
            await db.commit()
            done += 1
        return done

    def _box(self) -> SecretBox:
        return self.app.state.secret_box  # type: ignore[no-any-return]

    async def loop(self) -> None:
        while True:
            try:
                result = await self.run_once()
                if any(result.values()):
                    log.info("sweeper_tick", **result)
            except Exception as exc:
                log.exception("sweeper_failed", error=str(exc))
            await asyncio.sleep(self.settings.sweeper_interval_seconds)

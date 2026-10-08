"""Two-phase attendance (PDF §5, plan §3.5).

    /scan/options : validate the shared QR at the client's scanned_at, then hand out a
                    WebAuthn challenge bound to (student, session, phase).
    /scan/verify  : consume the challenge, verify the assertion (biometric/PIN on the
                    registered device), re-validate the QR at scanned_at, then write
                    TEMPORARY (START) or TEMPORARY -> CONFIRMED (FINAL) transactionally.

Rejected requests never mutate attendance; they are only audited.
"""

import json
import uuid
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Attendance, AttendanceEvent, AttendanceStatus
from app.repositories.attendance import AttendanceRepository
from app.schemas.attendance import (
    AttendanceOut,
    Phase,
    ScanOptionsResponse,
    ScanOutcome,
    ScanVerifyResponse,
)
from app.services.clients import AuthGateway, SessionGateway
from app.services.realtime import publish_counts
from common.audit import AuditEventType, write_audit
from common.errors import AppError, BadRequest, Conflict
from common.redis import redis_guard
from common.security.deps import CurrentUser
from common.time import from_ms, now_ms, utcnow

SERVICE = "attendance"
CHALLENGE_PREFIX = "wa:scan:"


def challenge_key(student_id: uuid.UUID, session_id: uuid.UUID | str, phase: str) -> str:
    return f"{CHALLENGE_PREFIX}{student_id}:{session_id}:{phase}"


class ScanService:
    def __init__(
        self,
        db: AsyncSession,
        redis: Redis,
        settings: Settings,
        auth: AuthGateway,
        sessions: SessionGateway,
    ) -> None:
        self.db = db
        self.redis = redis
        self.settings = settings
        self.auth = auth
        self.sessions = sessions
        self.records = AttendanceRepository(db)

    # ---- helpers ------------------------------------------------------------------------
    async def _reject(
        self, actor: CurrentUser, exc: AppError, *, session_id: Any = None, phase: str | None = None
    ) -> None:
        """Audit a rejected scan (attendance itself is never touched)."""
        sid = None
        try:
            sid = uuid.UUID(str(session_id)) if session_id else None
        except ValueError:
            sid = None
        write_audit(
            self.db,
            AuditEventType.SCAN_REJECTED,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type="scan",
            session_id=sid,
            metadata={"code": exc.code, "phase": phase, "status": exc.status_code},
        )
        await self.db.commit()

    def _event(
        self,
        record: Attendance,
        event: str,
        *,
        challenge: str | None,
        scanned_at_ms: int,
        meta: dict[str, Any],
    ) -> None:
        self.db.add(
            AttendanceEvent(
                attendance_id=record.id,
                event_type=event,
                challenge_id=challenge,
                scanned_at=from_ms(scanned_at_ms),
                meta=meta,
            )
        )

    # ---- step 1 ---------------------------------------------------------------------------
    async def options(
        self, actor: CurrentUser, qr_token: str, scanned_at: int
    ) -> ScanOptionsResponse:
        received_at = now_ms()
        try:
            qr = await self.sessions.validate(
                token=qr_token, student_id=actor.id, scanned_at=scanned_at, received_at=received_at
            )
        except AppError as exc:
            await self._reject(actor, exc)
            raise
        session_id = uuid.UUID(qr["session_id"])
        phase: Phase = qr["phase"]

        existing = await self.records.for_student_session(actor.id, session_id)
        try:
            early = self._early_outcome(existing, phase)
        except AppError as exc:
            await self._reject(actor, exc, session_id=session_id, phase=phase)
            raise
        if early is not None:
            return ScanOptionsResponse(
                outcome=early,
                session_id=session_id,
                phase=phase,
                record=AttendanceOut.model_validate(existing),
            )

        try:
            ceremony = await self.auth.assertion_options(actor.id)
        except AppError as exc:
            await self._reject(actor, exc, session_id=session_id, phase=phase)
            raise
        pending = {
            "challenge": ceremony["challenge"],
            "qr_token": qr_token,
            "qr_fingerprint": qr["qr_fingerprint"],
            "offering_id": qr["offering_id"],
            "scanned_at": scanned_at,
            "received_at": received_at,
        }
        async with redis_guard():
            await self.redis.set(
                challenge_key(actor.id, session_id, phase),
                json.dumps(pending),
                ex=self.settings.challenge_ttl_seconds,
            )
        return ScanOptionsResponse(
            outcome=ScanOutcome.CHALLENGE,
            session_id=session_id,
            phase=phase,
            options=ceremony["options"],
            expires_in=self.settings.challenge_ttl_seconds,
        )

    @staticmethod
    def _early_outcome(existing: Attendance | None, phase: Phase) -> ScanOutcome | None:
        """Skip the biometric step when the result is already known."""
        if phase == "START":
            return ScanOutcome.ALREADY_MARKED if existing else None
        if existing is None:
            raise Conflict(
                "No start-of-lecture scan found for you in this lecture", code="no_temporary_record"
            )
        if existing.status == AttendanceStatus.EXPIRED:
            raise Conflict(
                "Your attendance for this lecture has expired", code="attendance_expired"
            )
        return (
            ScanOutcome.ALREADY_CONFIRMED if existing.status == AttendanceStatus.CONFIRMED else None
        )

    # ---- step 2 ---------------------------------------------------------------------------
    async def verify(
        self,
        actor: CurrentUser,
        session_id: uuid.UUID,
        phase: Phase,
        assertion: dict[str, Any],
        device_info: dict[str, str] | None,
    ) -> ScanVerifyResponse:
        async with redis_guard():
            raw = await self.redis.getdel(challenge_key(actor.id, session_id, phase))
        if not raw:
            exc = BadRequest("Verification timed out, please scan again", code="challenge_expired")
            await self._reject(actor, exc, session_id=session_id, phase=phase)
            raise exc
        pending = json.loads(raw)
        try:
            cred = await self.auth.assertion_verify(actor.id, assertion, pending["challenge"])
            # Re-check the QR at the scan time: the lecture may have moved on meanwhile.
            await self.sessions.validate(
                token=pending["qr_token"],
                student_id=actor.id,
                scanned_at=pending["scanned_at"],
                received_at=pending["received_at"],
            )
            if phase == "START":
                record, outcome = await self._mark_start(
                    actor, session_id, pending, cred, device_info
                )
            else:
                record, outcome = await self._confirm_final(
                    actor, session_id, pending, cred, device_info
                )
        except AppError as exc:
            await self.db.rollback()
            await self._reject(actor, exc, session_id=session_id, phase=phase)
            raise
        if outcome in (ScanOutcome.MARKED, ScanOutcome.CONFIRMED):
            await publish_counts(self.redis, session_id, await self.records.counts(session_id))
        return ScanVerifyResponse(outcome=outcome, record=AttendanceOut.model_validate(record))

    async def _mark_start(
        self,
        actor: CurrentUser,
        session_id: uuid.UUID,
        pending: dict[str, Any],
        cred: dict[str, Any],
        device_info: dict[str, str] | None,
    ) -> tuple[Attendance, ScanOutcome]:
        new_id = await self.records.insert_temporary(
            {
                "student_id": actor.id,
                "lecture_session_id": session_id,
                "offering_id": uuid.UUID(pending["offering_id"]),
                "credential_id": uuid.UUID(cred["credential_id"]),
                "start_token_hash": pending["qr_fingerprint"],
                "start_scanned_at": from_ms(pending["scanned_at"]),
                "start_received_at": from_ms(pending["received_at"]),
                "started_at": utcnow(),
            }
        )
        record = await self.records.for_student_session(actor.id, session_id)
        assert record is not None
        if new_id is None:  # a concurrent/duplicate START already created the row
            await self.db.commit()
            return record, ScanOutcome.ALREADY_MARKED
        meta = {"credential_id": cred["credential_id"], "device": device_info or {}}
        self._event(
            record,
            "START_ATTENDANCE_ACCEPTED",
            challenge=pending["challenge"],
            scanned_at_ms=pending["scanned_at"],
            meta=meta,
        )
        write_audit(
            self.db,
            AuditEventType.START_ATTENDANCE_ACCEPTED,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type="attendance",
            entity_id=record.id,
            session_id=session_id,
            metadata={"scanned_at": pending["scanned_at"]},
        )
        await self.db.commit()
        return record, ScanOutcome.MARKED

    async def _confirm_final(
        self,
        actor: CurrentUser,
        session_id: uuid.UUID,
        pending: dict[str, Any],
        cred: dict[str, Any],
        device_info: dict[str, str] | None,
    ) -> tuple[Attendance, ScanOutcome]:
        # PDF §13: row lock so concurrent finalize requests transition the record once.
        record = await self.records.for_student_session(actor.id, session_id, for_update=True)
        if record is None:
            raise Conflict(
                "No start-of-lecture scan found for you in this lecture", code="no_temporary_record"
            )
        if record.status == AttendanceStatus.CONFIRMED:
            await self.db.commit()
            return record, ScanOutcome.ALREADY_CONFIRMED
        if record.status == AttendanceStatus.EXPIRED:
            raise Conflict(
                "Your attendance for this lecture has expired", code="attendance_expired"
            )
        record.status = AttendanceStatus.CONFIRMED
        record.final_token_hash = pending["qr_fingerprint"]
        record.final_scanned_at = from_ms(pending["scanned_at"])
        record.final_received_at = from_ms(pending["received_at"])
        record.confirmed_at = utcnow()
        meta = {
            "credential_id": cred["credential_id"],
            "device": device_info or {},
            "same_credential_as_start": str(record.credential_id) == cred["credential_id"],
        }
        self._event(
            record,
            "ATTENDANCE_CONFIRMED",
            challenge=pending["challenge"],
            scanned_at_ms=pending["scanned_at"],
            meta=meta,
        )
        write_audit(
            self.db,
            AuditEventType.ATTENDANCE_CONFIRMED,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type="attendance",
            entity_id=record.id,
            session_id=session_id,
            metadata={"scanned_at": pending["scanned_at"]},
        )
        await self.db.commit()
        return record, ScanOutcome.CONFIRMED

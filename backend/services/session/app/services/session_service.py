"""Lecture session lifecycle (PDF §11.1) and shared-QR validation at scan time (plan §3.5)."""

import json
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import LectureSession, SessionStatus
from app.repositories.sessions import SessionRepository
from app.schemas.session import QROut, QRValidateResponse, SessionOut, WSTicket
from app.services.clients import AcademicDirectory
from app.services.qr import QRCodec, QRPhase, SecretBox, new_secret, token_fingerprint
from app.services.realtime import publish
from common.audit import AuditEventType, write_audit
from common.errors import BadRequest, Conflict, Forbidden, NotFound
from common.internal import UpstreamError
from common.pagination import PageParams
from common.redis import redis_guard
from common.security.deps import CurrentUser
from common.security.rbac import Role
from common.time import from_ms, now_ms, to_ms, utcnow

SERVICE = "session"
WS_TICKET_PREFIX = "ws:ticket:"

# Allowed lecture transitions. Anything else is a 409.
TRANSITIONS: dict[SessionStatus, set[SessionStatus]] = {
    SessionStatus.CREATED: {SessionStatus.ACTIVE},
    SessionStatus.ACTIVE: {SessionStatus.FINAL_VERIFICATION},
    SessionStatus.FINAL_VERIFICATION: {SessionStatus.CLOSED},
    SessionStatus.CLOSED: set(),
}
PHASE_FOR_STATUS = {
    SessionStatus.ACTIVE: QRPhase.START,
    SessionStatus.FINAL_VERIFICATION: QRPhase.FINAL,
}


def session_out(s: LectureSession) -> SessionOut:
    return SessionOut(
        id=s.id,
        offering_id=s.offering_id,
        course_code=s.course_code,
        course_name=s.course_name,
        semester_name=s.semester_name,
        professor_id=s.professor_id,
        professor_ids=list(s.professor_ids),
        open_to_all=s.open_to_all,
        status=s.status,
        created_at=s.created_at,
        started_at=s.started_at,
        check_in_closes_at=s.check_in_closes_at,
        ended_at=s.ended_at,
        final_verification_expires_at=s.final_verification_expires_at,
        closed_at=s.closed_at,
    )


def status_event(s: LectureSession) -> dict[str, Any]:
    return {"type": "status", "session": session_out(s).model_dump(mode="json")}


class SessionService:
    def __init__(
        self,
        db: AsyncSession,
        redis: Redis,
        settings: Settings,
        box: SecretBox,
        academic: AcademicDirectory | None = None,
    ) -> None:
        self.db = db
        self.redis = redis
        self.settings = settings
        self.box = box
        self.codec = QRCodec(settings.qr_rotation_seconds)
        self.sessions = SessionRepository(db)
        self.academic = academic

    # ---- access ---------------------------------------------------------------------------
    async def owned(
        self, actor: CurrentUser, session_id: uuid.UUID, *, for_update: bool = False
    ) -> LectureSession:
        """The offering's professors (or an admin) only. Others get 404, never a hint."""
        session = await self.sessions.get(session_id, for_update=for_update)
        if session is None or (actor.role != Role.ADMIN and actor.id not in session.professor_ids):
            raise NotFound("Session not found", code="session_not_found")
        return session

    async def list_visible(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        statuses: list[SessionStatus] | None,
        offering_id: uuid.UUID | None,
    ) -> tuple[list[LectureSession], int]:
        professor_id = actor.id if actor.role == Role.PROFESSOR else None
        stmt = self.sessions.search(
            statuses=statuses, offering_id=offering_id, professor_id=professor_id
        )
        return await self.sessions.page(stmt, params)

    async def live(
        self, actor: CurrentUser, params: PageParams
    ) -> tuple[list[LectureSession], int]:
        """Students: lectures they may scan (enrolled, or open to all). Professors: their own."""
        live = [SessionStatus.ACTIVE, SessionStatus.FINAL_VERIFICATION]
        if actor.role == Role.STUDENT:
            assert self.academic is not None
            mine = await self.academic.student_offerings(actor.id)
            stmt = self.sessions.search(statuses=live, student_offerings=mine)
        elif actor.role == Role.PROFESSOR:
            stmt = self.sessions.search(statuses=live, professor_id=actor.id)
        else:
            stmt = self.sessions.search(statuses=live)
        return await self.sessions.page(stmt, params)

    # ---- lifecycle --------------------------------------------------------------------------
    def _audit(
        self,
        actor_id: uuid.UUID | None,
        actor_role: str | None,
        event: AuditEventType,
        s: LectureSession,
        **meta: Any,
    ) -> None:
        write_audit(
            self.db,
            event,
            service=SERVICE,
            actor_id=actor_id,
            actor_role=actor_role,
            entity_type="lecture_session",
            entity_id=s.id,
            session_id=s.id,
            metadata=meta,
        )

    async def create(
        self, actor: CurrentUser, offering_id: uuid.UUID, *, open_to_all: bool = False
    ) -> LectureSession:
        assert self.academic is not None
        try:
            offering = await self.academic.get_offering(offering_id)
        except UpstreamError as exc:
            if exc.status_code == 404:
                raise NotFound("Course offering not found", code="offering_not_found") from exc
            raise
        professors = [uuid.UUID(p) for p in offering["professor_ids"]]
        if actor.role != Role.ADMIN and actor.id not in professors:
            raise NotFound("Course offering not found", code="offering_not_found")
        if not offering["is_active"]:
            raise Conflict("This course offering is inactive", code="offering_inactive")
        if not professors:
            raise Conflict("No professor is assigned to this offering", code="no_professor")
        if await self.sessions.open_for_offering(offering_id):
            raise Conflict("This course already has an open lecture", code="session_already_open")
        primary = offering.get("primary_professor_id")
        session = self.sessions.add(
            LectureSession(
                offering_id=offering_id,
                course_code=offering["course_code"],
                course_name=offering["course_name"],
                semester_name=offering["semester_name"],
                professor_id=actor.id
                if actor.role != Role.ADMIN
                else uuid.UUID(primary or professors[0]),
                professor_ids=professors,
                open_to_all=open_to_all,
                status=SessionStatus.CREATED,
                qr_secret=self.box.seal(new_secret()),
            )
        )
        await self.db.flush()
        self._audit(
            actor.id,
            actor.role,
            AuditEventType.SESSION_CREATED,
            session,
            offering_id=str(offering_id),
            open_to_all=open_to_all,
        )
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "This course already has an open lecture", code="session_already_open"
            ) from exc
        await self.db.refresh(session)
        return session

    def _transition(self, s: LectureSession, to: SessionStatus) -> None:
        if to not in TRANSITIONS[s.status]:
            raise Conflict(
                f"Cannot move a {s.status.value} lecture to {to.value}", code="invalid_transition"
            )
        s.status = to

    async def start(self, actor: CurrentUser, session_id: uuid.UUID) -> LectureSession:
        s = await self.owned(actor, session_id, for_update=True)
        self._transition(s, SessionStatus.ACTIVE)
        s.started_at = utcnow()
        s.check_in_closes_at = s.started_at + timedelta(
            seconds=self.settings.check_in_window_seconds
        )
        self._audit(
            actor.id,
            actor.role,
            AuditEventType.SESSION_STARTED,
            s,
            check_in_window_seconds=self.settings.check_in_window_seconds,
        )
        await self.db.commit()
        await publish(self.redis, s.id, status_event(s))
        return s

    async def stop_check_in(self, actor: CurrentUser, session_id: uuid.UUID) -> LectureSession:
        """Hide the check-in QR now, before its timer runs out. Idempotent once closed."""
        s = await self.owned(actor, session_id, for_update=True)
        if s.status != SessionStatus.ACTIVE:
            raise Conflict(
                "Check-in can only be stopped while the lecture is running",
                code="check_in_not_open",
            )
        now = utcnow()
        if not s.check_in_open(now):
            await self.db.commit()
            return s
        s.check_in_closes_at = now
        self._audit(actor.id, actor.role, AuditEventType.CHECK_IN_STOPPED, s)
        await self.db.commit()
        await publish(self.redis, s.id, status_event(s))
        return s

    async def reopen_check_in(self, actor: CurrentUser, session_id: uuid.UUID) -> LectureSession:
        """Show the check-in QR again for another window (only while the lecture is ACTIVE)."""
        s = await self.owned(actor, session_id, for_update=True)
        if s.status != SessionStatus.ACTIVE:
            raise Conflict(
                "Check-in can only be reopened while the lecture is running",
                code="check_in_not_reopenable",
            )
        now = utcnow()
        s.check_in_closes_at = now + timedelta(seconds=self.settings.check_in_window_seconds)
        self._audit(
            actor.id,
            actor.role,
            AuditEventType.CHECK_IN_REOPENED,
            s,
            check_in_window_seconds=self.settings.check_in_window_seconds,
        )
        await self.db.commit()
        await publish(self.redis, s.id, status_event(s))
        return s

    async def end(
        self, actor: CurrentUser, session_id: uuid.UUID, window_seconds: int | None
    ) -> LectureSession:
        window = window_seconds or self.settings.final_window_seconds
        if (
            not self.settings.min_final_window_seconds
            <= window
            <= self.settings.max_final_window_seconds
        ):
            raise BadRequest(
                f"Final window must be between {self.settings.min_final_window_seconds} and "
                f"{self.settings.max_final_window_seconds} seconds",
                code="invalid_final_window",
            )
        s = await self.owned(actor, session_id, for_update=True)
        self._transition(s, SessionStatus.FINAL_VERIFICATION)
        s.ended_at = utcnow()
        s.final_verification_expires_at = s.ended_at + timedelta(seconds=window)
        self._audit(
            actor.id,
            actor.role,
            AuditEventType.FINAL_VERIFICATION_STARTED,
            s,
            window_seconds=window,
        )
        await self.db.commit()
        await publish(self.redis, s.id, status_event(s))
        return s

    async def close(self, actor: CurrentUser, session_id: uuid.UUID) -> LectureSession:
        s = await self.owned(actor, session_id, for_update=True)
        await self.close_locked(s, actor.id, actor.role, closed_at=utcnow(), reason="professor")
        return s

    async def close_locked(
        self,
        s: LectureSession,
        actor_id: uuid.UUID | None,
        actor_role: str | None,
        *,
        closed_at: datetime,
        reason: str,
    ) -> None:
        self._transition(s, SessionStatus.CLOSED)
        s.closed_at = closed_at
        self._audit(actor_id, actor_role, AuditEventType.SESSION_CLOSED, s, reason=reason)
        await self.db.commit()
        await publish(self.redis, s.id, status_event(s))

    # ---- QR ---------------------------------------------------------------------------------
    def current_qr(self, s: LectureSession, at_ms: int | None = None) -> QROut:
        phase = PHASE_FOR_STATUS.get(s.status)
        if phase is None:
            raise Conflict("QR is only shown while the lecture is live", code="session_not_live")
        now = at_ms or now_ms()
        if phase == QRPhase.START and not s.check_in_open(from_ms(now)):
            raise Conflict(
                "Check-in is closed; reopen it to show the QR again", code="check_in_closed"
            )
        token, payload = self.codec.issue(
            secret=self.box.open(s.qr_secret), session_id=str(s.id), phase=phase, now_ms=now
        )
        return QROut(
            token=token,
            url=f"{self.settings.frontend_url.rstrip('/')}/scan?t={token}",
            phase=phase,
            issued_at=payload.issued_at_ms,
            expires_at=payload.expires_at_ms,
            rotation_seconds=self.settings.qr_rotation_seconds,
            server_time=now,
        )

    async def validate_scan(
        self, token: str, student_id: uuid.UUID, scanned_at: int, received_at: int
    ) -> QRValidateResponse:
        """Validate a shared QR *as of the student's scan time* (plan §3.5, rules 1-3)."""
        s = self.settings
        # Rule 3 — anti-forgery: the client clock may only be trusted within tight bounds.
        if scanned_at > received_at + s.clock_skew_seconds * 1000:
            raise BadRequest("Scan time is in the future", code="scan_time_in_future")
        if received_at - scanned_at > s.max_scan_lag_seconds * 1000:
            raise Conflict("Scan is too old, please scan again", code="scan_too_old")

        payload = self.codec.peek(token)
        try:
            sid = uuid.UUID(payload.session_id)
        except ValueError as exc:
            raise BadRequest("Unrecognised QR code", code="qr_malformed") from exc
        session = await self.sessions.get(sid)
        if session is None:
            raise NotFound("Lecture not found", code="session_not_found")
        payload = self.codec.verify(token, self.box.open(session.qr_secret))

        # Rule 1 — the scan happened while this QR was on screen.
        if (
            not payload.issued_at_ms
            <= scanned_at
            <= payload.expires_at_ms + s.qr_grace_seconds * 1000
        ):
            raise Conflict("This QR had expired when it was scanned", code="qr_expired_at_scan")

        # Rule 2 — the scan happened inside the session window for its phase.
        started, ended, closed = (
            to_ms(d) if d else None
            for d in (session.started_at, session.ended_at, session.closed_at)
        )
        if payload.phase == QRPhase.START:
            ok = (
                started is not None
                and started <= scanned_at
                and (ended is None or scanned_at < ended)
            )
        else:
            ok = (
                ended is not None
                and ended <= scanned_at
                and (closed is None or scanned_at < closed)
            )
        if not ok:
            raise Conflict(
                "Scan is outside the lecture's window for this phase",
                code="scan_outside_session_window",
            )
        # Check-in closes a while after the start (reopening moves the close time forward).
        closes = to_ms(session.check_in_closes_at) if session.check_in_closes_at else None
        if payload.phase == QRPhase.START and closes is not None and scanned_at >= closes:
            raise Conflict("Check-in for this lecture has closed", code="check_in_closed")
        if session.attendance_finalized_at is not None:
            raise Conflict(
                "Attendance for this lecture is already finalised", code="session_finalized"
            )
        # Enrolled-only unless the professor opened this lecture to everyone.
        if not session.open_to_all:
            assert self.academic is not None
            if not await self.academic.is_enrolled(session.offering_id, student_id):
                raise Forbidden("You are not enrolled in this course", code="not_enrolled")

        return QRValidateResponse(
            session_id=session.id,
            offering_id=session.offering_id,
            professor_id=session.professor_id,
            phase=payload.phase,
            qr_fingerprint=token_fingerprint(token),
        )

    # ---- WebSocket tickets ---------------------------------------------------------------
    async def issue_ws_ticket(self, actor: CurrentUser, session_id: uuid.UUID) -> WSTicket:
        await self.owned(actor, session_id)
        ticket = secrets.token_urlsafe(32)
        async with redis_guard():
            await self.redis.set(
                WS_TICKET_PREFIX + ticket,
                json.dumps({"user_id": str(actor.id), "session_id": str(session_id)}),
                ex=self.settings.ws_ticket_ttl_seconds,
            )
        return WSTicket(ticket=ticket, expires_in=self.settings.ws_ticket_ttl_seconds)

    async def redeem_ws_ticket(self, ticket: str, session_id: uuid.UUID) -> uuid.UUID | None:
        async with redis_guard():
            raw = await self.redis.getdel(WS_TICKET_PREFIX + ticket)
        if not raw:
            return None
        data = json.loads(raw)
        if data["session_id"] != str(session_id):
            return None
        return uuid.UUID(data["user_id"])


__all__ = ["PHASE_FOR_STATUS", "TRANSITIONS", "SessionService", "from_ms", "session_out"]

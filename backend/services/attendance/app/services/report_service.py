"""Read side: a student's history/summary and a lecture's roster (with CSV export)."""

import csv
import io
import uuid

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AttendanceEvent, AttendanceStatus
from app.repositories.attendance import AttendanceRepository
from app.schemas.attendance import (
    Counts,
    CourseSummary,
    MyAttendance,
    SessionAttendance,
    SessionAttendanceRow,
    SessionBrief,
    StudentRef,
)
from app.services.clients import AcademicGateway, AuthGateway, SessionGateway
from app.services.realtime import publish_counts
from common.audit import AuditEventType, write_audit
from common.errors import NotFound
from common.internal import UpstreamError
from common.pagination import PageParams
from common.security.deps import CurrentUser
from common.security.rbac import Role
from common.time import utcnow

SERVICE = "attendance"


class ReportService:
    def __init__(
        self,
        db: AsyncSession,
        auth: AuthGateway,
        sessions: SessionGateway,
        academic: AcademicGateway,
    ) -> None:
        self.db = db
        self.auth = auth
        self.sessions = sessions
        self.academic = academic
        self.records = AttendanceRepository(db)

    async def my_history(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        offering_id: uuid.UUID | None,
        status: AttendanceStatus | None,
    ) -> tuple[list[MyAttendance], int]:
        rows, total = await self.records.page(
            self.records.for_student(actor.id, offering_id=offering_id, status=status), params
        )
        briefs = await self.sessions.lookup([r.lecture_session_id for r in rows])
        items = []
        for r in rows:
            item = MyAttendance.model_validate(r)
            if brief := briefs.get(r.lecture_session_id):
                item.session = SessionBrief.model_validate(brief)
            items.append(item)
        return items, total

    async def my_summary(self, actor: CurrentUser) -> list[CourseSummary]:
        per_offering = await self.records.per_offering_for_student(actor.id)
        enrolled = set(await self.academic.student_offerings(actor.id))
        ids = sorted(enrolled | set(per_offering))
        offerings = await self.academic.lookup(ids)
        held_by = await self.sessions.lectures_held(ids)
        out = []
        for oid in ids:
            if (o := offerings.get(oid)) is None:
                continue
            counts = per_offering.get(oid, Counts())
            held = held_by.get(oid, 0)
            out.append(
                CourseSummary(
                    offering_id=oid,
                    course_code=o["course_code"],
                    course_name=o["course_name"],
                    semester=o["semester_name"],
                    enrolled=oid in enrolled,
                    lectures_held=held,
                    confirmed=counts.confirmed,
                    expired=counts.expired,
                    temporary=counts.temporary,
                    percentage=round(100 * counts.confirmed / held, 1) if held else 0.0,
                )
            )
        return sorted(out, key=lambda c: (c.semester, c.course_code))

    async def _session_for(self, actor: CurrentUser, session_id: uuid.UUID) -> SessionBrief:
        """Owning professor or admin only; everyone else gets a 404."""
        try:
            data = await self.sessions.get(session_id)
        except UpstreamError as exc:
            if exc.status_code == 404:
                raise NotFound("Session not found", code="session_not_found") from exc
            raise
        if actor.role != Role.ADMIN and str(actor.id) not in data.get("professor_ids", []):
            raise NotFound("Session not found", code="session_not_found")
        return SessionBrief.model_validate(data)

    async def session_roster(self, actor: CurrentUser, session_id: uuid.UUID) -> SessionAttendance:
        brief = await self._session_for(actor, session_id)
        rows = await self.records.for_session(session_id)
        present = {r.student_id for r in rows}
        missing = [s for s in await self.academic.roster(brief.offering_id) if s not in present]
        people = await self.auth.lookup([*present, *missing])
        records = []
        for r in rows:
            row = SessionAttendanceRow.model_validate(r)
            if person := people.get(r.student_id):
                row.student = StudentRef.model_validate(person)
            records.append(row)
        absent = [StudentRef.model_validate(people[s]) for s in missing if s in people]
        return SessionAttendance(
            session=brief,
            counts=await self.records.counts(session_id),
            records=records,
            absent=sorted(absent, key=lambda p: p.name),
        )

    async def session_csv(self, actor: CurrentUser, session_id: uuid.UUID) -> tuple[str, str]:
        roster = await self.session_roster(actor, session_id)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "name",
                "email",
                "status",
                "source",
                "start_scanned_at",
                "final_scanned_at",
                "confirmed_at",
            ]
        )
        for r in roster.records:
            writer.writerow(
                [
                    r.student.name if r.student else "",
                    r.student.email if r.student else str(r.student_id),
                    r.status.value,
                    r.source.value,
                    r.start_scanned_at.isoformat() if r.start_scanned_at else "",
                    r.final_scanned_at.isoformat() if r.final_scanned_at else "",
                    r.confirmed_at.isoformat() if r.confirmed_at else "",
                ]
            )
        for p in roster.absent:
            writer.writerow([p.name, p.email, "ABSENT", "", "", "", ""])
        started = (
            roster.session.started_at.date().isoformat() if roster.session.started_at else "draft"
        )
        return buf.getvalue(), f"{roster.session.course_code}_{started}_attendance.csv"


async def expire_session(db: AsyncSession, redis: Redis, session_id: uuid.UUID) -> int:
    """TEMPORARY -> EXPIRED for a closed lecture. Idempotent (second call expires 0)."""
    repo = AttendanceRepository(db)
    ids = await repo.expire_temporary(session_id, utcnow())
    for att_id in ids:
        db.add(AttendanceEvent(attendance_id=att_id, event_type="ATTENDANCE_EXPIRED", meta={}))
    if ids:
        write_audit(
            db,
            AuditEventType.ATTENDANCE_EXPIRED,
            service=SERVICE,
            actor_role="SYSTEM",
            entity_type="lecture_session",
            entity_id=session_id,
            session_id=session_id,
            metadata={"expired": len(ids)},
        )
    await db.commit()
    if ids:
        await publish_counts(redis, session_id, await repo.counts(session_id))
    return len(ids)

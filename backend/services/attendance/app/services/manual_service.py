"""Professors add attendance by roll number: CONFIRMED directly, in any lecture state.

Only the lecture's own professors may do it (the permission is professor-only, admins don't
hold it). Students must be enrolled in the offering unless the lecture is open to all.
A student who checked in but never confirmed (TEMPORARY / EXPIRED) is confirmed in place;
the row keeps its scan evidence and gains `marked_by`.
"""

import uuid

from redis.asyncio import Redis
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Attendance, AttendanceEvent, AttendanceSource, AttendanceStatus
from app.repositories.attendance import AttendanceRepository
from app.schemas.attendance import (
    ManualMarkResponse,
    ManualMarkResult,
    ManualOutcome,
    StudentRef,
)
from app.services.clients import AcademicGateway, AuthGateway, SessionGateway
from app.services.realtime import publish_counts
from common.audit import AuditEventType, write_audit
from common.errors import NotFound
from common.internal import UpstreamError
from common.security.deps import CurrentUser
from common.time import utcnow

SERVICE = "attendance"
EVENT = "ATTENDANCE_MARKED_MANUALLY"


def normalise(roll_nos: list[str]) -> list[str]:
    """Trimmed, upper-cased, de-duplicated (first occurrence wins), blanks dropped."""
    seen: dict[str, None] = {}
    for raw in roll_nos:
        roll = raw.strip().upper()
        if roll:
            seen.setdefault(roll, None)
    return list(seen)


class ManualService:
    def __init__(
        self,
        db: AsyncSession,
        redis: Redis,
        auth: AuthGateway,
        sessions: SessionGateway,
        academic: AcademicGateway,
    ) -> None:
        self.db = db
        self.redis = redis
        self.auth = auth
        self.sessions = sessions
        self.academic = academic
        self.records = AttendanceRepository(db)

    async def _lecture(self, actor: CurrentUser, session_id: uuid.UUID) -> dict:  # type: ignore[type-arg]
        try:
            data = await self.sessions.get(session_id)
        except UpstreamError as exc:
            if exc.status_code == 404:
                raise NotFound("Session not found", code="session_not_found") from exc
            raise
        if str(actor.id) not in data.get("professor_ids", []):
            raise NotFound("Session not found", code="session_not_found")
        return data

    async def mark(
        self, actor: CurrentUser, session_id: uuid.UUID, roll_nos: list[str]
    ) -> ManualMarkResponse:
        lecture = await self._lecture(actor, session_id)
        offering_id = uuid.UUID(lecture["offering_id"])
        wanted = normalise(roll_nos)
        found = await self.academic.students_by_roll(wanted)
        roster = (
            None if lecture.get("open_to_all") else set(await self.academic.roster(offering_id))
        )
        people = await self.auth.lookup(list(found.values()))

        results: list[ManualMarkResult] = []
        changed = 0
        for roll in wanted:
            student_id = found.get(roll)
            if student_id is None:
                results.append(ManualMarkResult(roll_no=roll, outcome=ManualOutcome.NOT_FOUND))
                continue
            person = people.get(student_id)
            ref = StudentRef.model_validate(person) if person else None
            if roster is not None and student_id not in roster:
                results.append(
                    ManualMarkResult(roll_no=roll, outcome=ManualOutcome.NOT_ENROLLED, student=ref)
                )
                continue
            outcome, record = await self._mark_one(actor, session_id, offering_id, student_id)
            if outcome != ManualOutcome.ALREADY_CONFIRMED:
                changed += 1
                self.db.add(
                    AttendanceEvent(
                        attendance_id=record.id,
                        event_type=EVENT,
                        meta={"roll_no": roll, "outcome": outcome.value, "by": str(actor.id)},
                    )
                )
                write_audit(
                    self.db,
                    AuditEventType.ATTENDANCE_MARKED_MANUALLY,
                    service=SERVICE,
                    actor_id=actor.id,
                    actor_role=actor.role,
                    entity_type="attendance",
                    entity_id=record.id,
                    session_id=session_id,
                    metadata={
                        "student_id": str(student_id),
                        "roll_no": roll,
                        "outcome": outcome.value,
                        "lecture_status": lecture.get("status"),
                    },
                )
            results.append(ManualMarkResult(roll_no=roll, outcome=outcome, student=ref))
        await self.db.commit()
        counts = await self.records.counts(session_id)
        if changed:
            await publish_counts(self.redis, session_id, counts)
        return ManualMarkResponse(results=results, counts=counts)

    async def _mark_one(
        self,
        actor: CurrentUser,
        session_id: uuid.UUID,
        offering_id: uuid.UUID,
        student_id: uuid.UUID,
    ) -> tuple[ManualOutcome, Attendance]:
        now = utcnow()
        new_id = await self.db.scalar(
            insert(Attendance)
            .values(
                id=uuid.uuid4(),
                student_id=student_id,
                lecture_session_id=session_id,
                offering_id=offering_id,
                status=AttendanceStatus.CONFIRMED,
                source=AttendanceSource.MANUAL,
                marked_by=actor.id,
                started_at=now,
                confirmed_at=now,
            )
            .on_conflict_do_nothing(constraint="uq_attendance_student_session")
            .returning(Attendance.id)
        )
        # Locked read: a concurrent scan can't confirm/expire the row under us.
        record = await self.records.for_student_session(student_id, session_id, for_update=True)
        assert record is not None
        if new_id is not None:
            return ManualOutcome.MARKED, record
        if record.status == AttendanceStatus.CONFIRMED:
            return ManualOutcome.ALREADY_CONFIRMED, record
        record.status = AttendanceStatus.CONFIRMED
        record.confirmed_at = now
        record.expired_at = None
        record.marked_by = actor.id
        return ManualOutcome.CONFIRMED, record

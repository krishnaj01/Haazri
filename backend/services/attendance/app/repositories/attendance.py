import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.models import Attendance, AttendanceStatus
from app.schemas.attendance import Counts
from common.repository import BaseRepository


class AttendanceRepository(BaseRepository[Attendance]):
    model = Attendance
    not_found_code = "attendance_not_found"

    async def for_student_session(
        self, student_id: uuid.UUID, session_id: uuid.UUID, *, for_update: bool = False
    ) -> Attendance | None:
        stmt = select(Attendance).where(
            Attendance.student_id == student_id, Attendance.lecture_session_id == session_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        return await self.db.scalar(stmt)

    async def insert_temporary(self, values: dict[str, Any]) -> uuid.UUID | None:
        """INSERT … ON CONFLICT DO NOTHING. Returns the new id, or None if already marked."""
        stmt = (
            insert(Attendance)
            .values(id=uuid.uuid4(), status=AttendanceStatus.TEMPORARY, **values)
            .on_conflict_do_nothing(constraint="uq_attendance_student_session")
            .returning(Attendance.id)
        )
        return await self.db.scalar(stmt)

    async def counts(self, session_id: uuid.UUID) -> Counts:
        rows = await self.db.execute(
            select(Attendance.status, func.count())
            .where(Attendance.lecture_session_id == session_id)
            .group_by(Attendance.status)
        )
        return Counts(**{status.value.lower(): n for status, n in rows.all()})

    def for_student(
        self,
        student_id: uuid.UUID,
        *,
        offering_id: uuid.UUID | None,
        status: AttendanceStatus | None,
    ) -> Select[Any]:
        stmt = (
            select(Attendance)
            .where(Attendance.student_id == student_id)
            .order_by(Attendance.started_at.desc())
        )
        if offering_id:
            stmt = stmt.where(Attendance.offering_id == offering_id)
        if status:
            stmt = stmt.where(Attendance.status == status)
        return stmt

    async def for_session(self, session_id: uuid.UUID) -> list[Attendance]:
        return list(
            await self.db.scalars(
                select(Attendance)
                .where(Attendance.lecture_session_id == session_id)
                .order_by(Attendance.started_at)
            )
        )

    async def for_lectures(
        self, lecture_ids: list[uuid.UUID], *, student_id: uuid.UUID | None = None
    ) -> list[Attendance]:
        if not lecture_ids:
            return []
        stmt = select(Attendance).where(Attendance.lecture_session_id.in_(lecture_ids))
        if student_id is not None:
            stmt = stmt.where(Attendance.student_id == student_id)
        return list(await self.db.scalars(stmt))

    async def per_offering_for_student(self, student_id: uuid.UUID) -> dict[uuid.UUID, Counts]:
        rows = await self.db.execute(
            select(Attendance.offering_id, Attendance.status, func.count())
            .where(Attendance.student_id == student_id)
            .group_by(Attendance.offering_id, Attendance.status)
        )
        out: dict[uuid.UUID, Counts] = {}
        for offering_id, status, n in rows.all():
            setattr(out.setdefault(offering_id, Counts()), status.value.lower(), n)
        return out

    async def expire_temporary(self, session_id: uuid.UUID, at: datetime) -> list[uuid.UUID]:
        rows = await self.db.scalars(
            update(Attendance)
            .where(
                Attendance.lecture_session_id == session_id,
                Attendance.status == AttendanceStatus.TEMPORARY,
            )
            .values(status=AttendanceStatus.EXPIRED, expired_at=at)
            .returning(Attendance.id)
        )
        return list(rows)

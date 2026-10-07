import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select

from app.models import Course, LectureSession, SessionStatus
from common.repository import BaseRepository


class SessionRepository(BaseRepository[LectureSession]):
    model = LectureSession
    not_found_code = "session_not_found"

    async def get(self, id_: uuid.UUID, *, for_update: bool = False) -> LectureSession | None:
        stmt = select(LectureSession).where(LectureSession.id == id_)
        if for_update:
            stmt = stmt.with_for_update(of=LectureSession)
        return await self.db.scalar(stmt)

    def search(
        self,
        *,
        statuses: Sequence[SessionStatus] | None = None,
        course_id: uuid.UUID | None = None,
        professor_id: uuid.UUID | None = None,
    ) -> Select[Any]:
        stmt = select(LectureSession).order_by(LectureSession.created_at.desc())
        if statuses:
            stmt = stmt.where(LectureSession.status.in_(statuses))
        if course_id:
            stmt = stmt.where(LectureSession.course_id == course_id)
        if professor_id:
            stmt = stmt.where(LectureSession.professor_id == professor_id)
        return stmt

    async def open_for_course(self, course_id: uuid.UUID) -> LectureSession | None:
        return await self.db.scalar(
            select(LectureSession).where(
                LectureSession.course_id == course_id, LectureSession.status != SessionStatus.CLOSED
            )
        )

    async def due_for_close(self, now: datetime) -> list[LectureSession]:
        return list(
            await self.db.scalars(
                select(LectureSession)
                .where(
                    LectureSession.status == SessionStatus.FINAL_VERIFICATION,
                    LectureSession.final_verification_expires_at <= now,
                )
                .with_for_update(of=LectureSession, skip_locked=True)
            )
        )

    async def due_for_expiry(self, closed_before: datetime) -> list[LectureSession]:
        return list(
            await self.db.scalars(
                select(LectureSession).where(
                    LectureSession.status == SessionStatus.CLOSED,
                    LectureSession.attendance_finalized_at.is_(None),
                    LectureSession.closed_at <= closed_before,
                )
            )
        )

    async def many(self, ids: list[uuid.UUID]) -> list[LectureSession]:
        if not ids:
            return []
        return list(await self.db.scalars(select(LectureSession).where(LectureSession.id.in_(ids))))

    async def course_stats(self, course_ids: list[uuid.UUID]) -> list[tuple[Course, int]]:
        if not course_ids:
            return []
        held = (
            select(LectureSession.course_id, func.count().label("held"))
            .where(LectureSession.status == SessionStatus.CLOSED)
            .group_by(LectureSession.course_id)
            .subquery()
        )
        rows = await self.db.execute(
            select(Course, func.coalesce(held.c.held, 0))
            .outerjoin(held, held.c.course_id == Course.id)
            .where(Course.id.in_(course_ids))
            .order_by(Course.code)
        )
        return [(course, int(n)) for course, n in rows.all()]

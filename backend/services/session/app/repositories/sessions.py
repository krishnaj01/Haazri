import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, or_, select

from app.models import LectureSession, SessionStatus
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
        offering_id: uuid.UUID | None = None,
        professor_id: uuid.UUID | None = None,
        student_offerings: list[uuid.UUID] | None = None,
    ) -> Select[Any]:
        stmt = select(LectureSession).order_by(LectureSession.created_at.desc())
        if statuses:
            stmt = stmt.where(LectureSession.status.in_(statuses))
        if offering_id:
            stmt = stmt.where(LectureSession.offering_id == offering_id)
        if professor_id:
            stmt = stmt.where(LectureSession.professor_ids.contains([professor_id]))
        if student_offerings is not None:  # what a student may scan: enrolled or open lectures
            stmt = stmt.where(
                or_(
                    LectureSession.open_to_all.is_(True),
                    LectureSession.offering_id.in_(student_offerings),
                )
            )
        return stmt

    async def open_for_offering(self, offering_id: uuid.UUID) -> LectureSession | None:
        return await self.db.scalar(
            select(LectureSession).where(
                LectureSession.offering_id == offering_id,
                LectureSession.status != SessionStatus.CLOSED,
            )
        )

    async def count_for_offering(self, offering_id: uuid.UUID) -> int:
        return int(
            await self.db.scalar(
                select(func.count())
                .select_from(LectureSession)
                .where(LectureSession.offering_id == offering_id)
            )
            or 0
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

    async def held(
        self,
        *,
        offering_ids: list[uuid.UUID] | None,
        professor_id: uuid.UUID | None,
        since: datetime | None,
    ) -> Sequence[LectureSession]:
        """CLOSED lectures (the attendance denominator), oldest first."""
        stmt = select(LectureSession).where(
            LectureSession.status == SessionStatus.CLOSED, LectureSession.started_at.is_not(None)
        )
        if offering_ids is not None:
            stmt = stmt.where(LectureSession.offering_id.in_(offering_ids))
        if professor_id is not None:
            stmt = stmt.where(LectureSession.professor_ids.contains([professor_id]))
        if since is not None:
            stmt = stmt.where(LectureSession.started_at >= since)
        return (await self.db.scalars(stmt.order_by(LectureSession.started_at))).all()

    async def lectures_held(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not offering_ids:
            return {}
        rows = await self.db.execute(
            select(LectureSession.offering_id, func.count())
            .where(
                LectureSession.offering_id.in_(offering_ids),
                LectureSession.status == SessionStatus.CLOSED,
            )
            .group_by(LectureSession.offering_id)
        )
        return {oid: int(n) for oid, n in rows.all()}

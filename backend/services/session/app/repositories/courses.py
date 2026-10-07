import uuid
from typing import Any

from sqlalchemy import Select, exists, func, or_, select

from app.models import Course, LectureSession
from common.repository import BaseRepository


class CourseRepository(BaseRepository[Course]):
    model = Course
    not_found_code = "course_not_found"

    async def by_code(self, code: str) -> Course | None:
        return await self.db.scalar(select(Course).where(Course.code == code))

    def search(
        self,
        *,
        q: str | None = None,
        semester: str | None = None,
        professor_id: uuid.UUID | None = None,
        active: bool | None = None,
    ) -> Select[Any]:
        stmt = select(Course).order_by(Course.code)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(
                or_(func.lower(Course.code).like(like), func.lower(Course.name).like(like))
            )
        if semester:
            stmt = stmt.where(Course.semester == semester)
        if professor_id:
            stmt = stmt.where(Course.professor_id == professor_id)
        if active is not None:
            stmt = stmt.where(Course.is_active == active)
        return stmt

    async def has_sessions(self, course_id: uuid.UUID) -> bool:
        return bool(
            await self.db.scalar(select(exists().where(LectureSession.course_id == course_id)))
        )

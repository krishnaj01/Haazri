import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Course
from app.repositories.courses import CourseRepository
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate, ProfessorRef
from app.services.clients import AuthDirectory
from common.audit import AuditEventType, write_audit
from common.errors import BadRequest, Conflict, NotFound
from common.internal import UpstreamError
from common.pagination import PageParams
from common.security.deps import CurrentUser
from common.security.rbac import Role

SERVICE = "session"


class CourseService:
    def __init__(self, db: AsyncSession, auth: AuthDirectory) -> None:
        self.db = db
        self.auth = auth
        self.courses = CourseRepository(db)

    async def _validate_professor(self, professor_id: uuid.UUID) -> None:
        try:
            user = await self.auth.get_user(professor_id)
        except UpstreamError as exc:
            if exc.status_code == 404:
                raise BadRequest("Professor not found", code="invalid_professor") from exc
            raise
        if user.get("role") != Role.PROFESSOR or user.get("status") != "ACTIVE":
            raise BadRequest("Assignee must be an active professor", code="invalid_professor")

    async def to_out(self, courses: list[Course]) -> list[CourseOut]:
        people = await self.auth.lookup([c.professor_id for c in courses])
        out: list[CourseOut] = []
        for c in courses:
            prof = people.get(c.professor_id)
            item = CourseOut.model_validate(c)
            item.professor = ProfessorRef.model_validate(prof) if prof else None
            out.append(item)
        return out

    def _audit(
        self, actor: CurrentUser, event: AuditEventType, course: Course, **meta: Any
    ) -> None:
        write_audit(
            self.db,
            event,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type="course",
            entity_id=course.id,
            metadata=meta,
        )

    async def create(self, actor: CurrentUser, body: CourseCreate) -> Course:
        if await self.courses.by_code(body.code):
            raise Conflict("A course with this code already exists", code="course_code_taken")
        await self._validate_professor(body.professor_id)
        course = self.courses.add(Course(**body.model_dump()))
        await self.db.flush()
        self._audit(actor, AuditEventType.COURSE_CREATED, course, code=course.code)
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "A course with this code already exists", code="course_code_taken"
            ) from exc
        return course

    async def get_visible(self, actor: CurrentUser, course_id: uuid.UUID) -> Course:
        course = await self.courses.get_or_404(course_id)
        if actor.role == Role.PROFESSOR and course.professor_id != actor.id:
            raise NotFound("Course not found", code="course_not_found")
        if actor.role == Role.STUDENT and not course.is_active:
            raise NotFound("Course not found", code="course_not_found")
        return course

    async def list_visible(
        self,
        actor: CurrentUser,
        params: PageParams,
        *,
        q: str | None,
        semester: str | None,
        professor_id: uuid.UUID | None,
        active: bool | None,
    ) -> tuple[list[Course], int]:
        if actor.role == Role.PROFESSOR:
            professor_id = actor.id
        elif actor.role == Role.STUDENT:
            active = True
        stmt = self.courses.search(q=q, semester=semester, professor_id=professor_id, active=active)
        return await self.courses.page(stmt, params)

    async def update(self, actor: CurrentUser, course_id: uuid.UUID, body: CourseUpdate) -> Course:
        course = await self.courses.get_or_404(course_id, for_update=True)
        changes = body.model_dump(exclude_unset=True, exclude_none=True)
        if "professor_id" in changes and changes["professor_id"] != course.professor_id:
            await self._validate_professor(changes["professor_id"])
        for key, value in changes.items():
            setattr(course, key, value)
        self._audit(
            actor,
            AuditEventType.COURSE_UPDATED,
            course,
            changes={k: str(v) for k, v in changes.items()},
        )
        await self.db.commit()
        return course

    async def delete(self, actor: CurrentUser, course_id: uuid.UUID) -> None:
        course = await self.courses.get_or_404(course_id, for_update=True)
        if await self.courses.has_sessions(course_id):
            raise Conflict(
                "Course has lecture history; deactivate it instead", code="course_has_sessions"
            )
        self._audit(actor, AuditEventType.COURSE_DELETED, course, code=course.code)
        await self.db.delete(course)
        await self.db.commit()

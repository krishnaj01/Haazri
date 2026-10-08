"""Departments, semesters and the course catalog (admin-managed)."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Course, Department, Semester
from app.repositories.academic import CourseRepository, DepartmentRepository, SemesterRepository
from app.schemas.structure import (
    CourseCreate,
    CourseOut,
    CourseUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    SemesterCreate,
    SemesterUpdate,
)
from app.services.audit import audit
from common.audit import AuditEventType
from common.errors import BadRequest, Conflict
from common.security.deps import CurrentUser


class StructureService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.departments = DepartmentRepository(db)
        self.semesters = SemesterRepository(db)
        self.courses = CourseRepository(db)

    async def _commit(self, conflict: str, code: str) -> None:
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(conflict, code=code) from exc

    # ---- departments ------------------------------------------------------------------
    async def create_department(self, actor: CurrentUser, body: DepartmentCreate) -> Department:
        if await self.departments.by_codes([body.code]):
            raise Conflict("Department code already exists", code="department_code_taken")
        dept = self.departments.add(Department(code=body.code, name=body.name))
        await self.db.flush()
        audit(
            self.db, actor, AuditEventType.DEPARTMENT_CREATED, "department", dept.id, code=dept.code
        )
        await self._commit("Department code already exists", "department_code_taken")
        return dept

    async def update_department(
        self, actor: CurrentUser, dept_id: uuid.UUID, body: DepartmentUpdate
    ) -> Department:
        dept = await self.departments.get_or_404(dept_id, for_update=True)
        if body.name:
            dept.name = body.name
        audit(
            self.db, actor, AuditEventType.DEPARTMENT_UPDATED, "department", dept.id, name=dept.name
        )
        await self.db.commit()
        return dept

    async def delete_department(self, actor: CurrentUser, dept_id: uuid.UUID) -> None:
        dept = await self.departments.get_or_404(dept_id, for_update=True)
        if await self.departments.in_use(dept_id):
            raise Conflict("Department is used by courses or people", code="department_in_use")
        audit(
            self.db, actor, AuditEventType.DEPARTMENT_DELETED, "department", dept.id, code=dept.code
        )
        await self.db.delete(dept)
        await self.db.commit()

    # ---- semesters ----------------------------------------------------------------------
    async def _clear_current(self) -> None:
        current = await self.semesters.current(for_update=True)
        if current:
            current.is_current = False
            await self.db.flush()

    async def create_semester(self, actor: CurrentUser, body: SemesterCreate) -> Semester:
        if await self.semesters.by_codes([body.code]):
            raise Conflict("Semester code already exists", code="semester_code_taken")
        if body.is_current:
            await self._clear_current()
        sem = self.semesters.add(Semester(**body.model_dump()))
        await self.db.flush()
        audit(self.db, actor, AuditEventType.SEMESTER_CREATED, "semester", sem.id, code=sem.code)
        await self._commit("Semester code already exists", "semester_code_taken")
        return sem

    async def update_semester(
        self, actor: CurrentUser, sem_id: uuid.UUID, body: SemesterUpdate
    ) -> Semester:
        sem = await self.semesters.get_or_404(sem_id, for_update=True)
        changes = body.model_dump(exclude_unset=True, exclude_none=True)
        start = changes.get("start_date", sem.start_date)
        end = changes.get("end_date", sem.end_date)
        if end <= start:
            raise BadRequest("end_date must be after start_date", code="invalid_dates")
        for key, value in changes.items():
            setattr(sem, key, value)
        audit(
            self.db,
            actor,
            AuditEventType.SEMESTER_UPDATED,
            "semester",
            sem.id,
            changes={k: str(v) for k, v in changes.items()},
        )
        await self.db.commit()
        return sem

    async def make_current(self, actor: CurrentUser, sem_id: uuid.UUID) -> Semester:
        sem = await self.semesters.get_or_404(sem_id, for_update=True)
        if not sem.is_current:
            await self._clear_current()
            sem.is_current = True
            audit(
                self.db, actor, AuditEventType.SEMESTER_UPDATED, "semester", sem.id, is_current=True
            )
            await self._commit("Another semester became current", "semester_current_conflict")
        return sem

    async def delete_semester(self, actor: CurrentUser, sem_id: uuid.UUID) -> None:
        sem = await self.semesters.get_or_404(sem_id, for_update=True)
        if await self.semesters.has_offerings(sem_id):
            raise Conflict("Semester has course offerings", code="semester_in_use")
        audit(self.db, actor, AuditEventType.SEMESTER_DELETED, "semester", sem.id, code=sem.code)
        await self.db.delete(sem)
        await self.db.commit()

    # ---- course catalog -----------------------------------------------------------------
    async def course_out(self, courses: list[Course]) -> list[CourseOut]:
        counts = await self.courses.offering_counts([c.id for c in courses])
        return [
            CourseOut.model_validate(c).model_copy(update={"offerings_count": counts.get(c.id, 0)})
            for c in courses
        ]

    async def _check_department(self, dept_id: uuid.UUID | None) -> None:
        if dept_id and await self.departments.get(dept_id) is None:
            raise BadRequest("Department not found", code="invalid_department")

    async def create_course(self, actor: CurrentUser, body: CourseCreate) -> Course:
        if await self.courses.by_codes([body.code]):
            raise Conflict("A course with this code already exists", code="course_code_taken")
        await self._check_department(body.department_id)
        course = self.courses.add(Course(**body.model_dump()))
        await self.db.flush()
        audit(self.db, actor, AuditEventType.COURSE_CREATED, "course", course.id, code=course.code)
        await self._commit("A course with this code already exists", "course_code_taken")
        await self.db.refresh(course)
        return course

    async def update_course(
        self, actor: CurrentUser, course_id: uuid.UUID, body: CourseUpdate
    ) -> Course:
        course = await self.courses.get_or_404(course_id, for_update=True)
        changes = body.model_dump(exclude_unset=True)
        if changes.get("department_id"):
            await self._check_department(changes["department_id"])
        for key in ("name", "is_active", "credits"):
            if key in changes and (changes[key] is not None or key == "credits"):
                setattr(course, key, changes[key])
        if "department_id" in changes:
            course.department_id = changes["department_id"]
        audit(
            self.db,
            actor,
            AuditEventType.COURSE_UPDATED,
            "course",
            course.id,
            changes={k: str(v) for k, v in changes.items()},
        )
        await self.db.commit()
        await self.db.refresh(course)
        return course

    async def delete_course(self, actor: CurrentUser, course_id: uuid.UUID) -> None:
        course = await self.courses.get_or_404(course_id, for_update=True)
        if (await self.courses.offering_counts([course_id])).get(course_id):
            raise Conflict(
                "Course has been offered; deactivate it instead", code="course_has_offerings"
            )
        audit(self.db, actor, AuditEventType.COURSE_DELETED, "course", course.id, code=course.code)
        await self.db.delete(course)
        await self.db.commit()

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import Select, exists, func, or_, select

from app.models import (
    AcademicProfile,
    Course,
    CourseOffering,
    Department,
    Enrollment,
    OfferingProfessor,
    Program,
    Semester,
)
from common.repository import BaseRepository
from common.security.rbac import Role


def _like(q: str) -> str:
    return f"%{q.strip().lower()}%"


class _Repo[M](BaseRepository[M]):
    """Row locks cover only the model's own table (eager joins may be outer joins)."""

    async def get(self, id_: uuid.UUID, *, for_update: bool = False) -> M | None:
        stmt = self.query().where(self.model.id == id_)  # type: ignore[attr-defined]
        if for_update:
            stmt = stmt.with_for_update(of=self.model)
        return await self.db.scalar(stmt)  # type: ignore[no-any-return]


class DepartmentRepository(_Repo[Department]):
    model = Department
    not_found_code = "department_not_found"

    async def by_codes(self, codes: Iterable[str]) -> dict[str, Department]:
        codes = list(set(codes))
        if not codes:
            return {}
        rows = await self.db.scalars(select(Department).where(Department.code.in_(codes)))
        return {d.code: d for d in rows}

    def search(self, q: str | None) -> Select[Any]:
        stmt = select(Department).order_by(Department.code)
        if q:
            stmt = stmt.where(
                or_(
                    func.lower(Department.code).like(_like(q)),
                    func.lower(Department.name).like(_like(q)),
                )
            )
        return stmt

    async def in_use(self, department_id: uuid.UUID) -> bool:
        return bool(
            await self.db.scalar(
                select(
                    exists().where(Course.department_id == department_id)
                    | exists().where(AcademicProfile.department_id == department_id)
                )
            )
        )


class SemesterRepository(_Repo[Semester]):
    model = Semester
    not_found_code = "semester_not_found"

    async def by_codes(self, codes: Iterable[str]) -> dict[str, Semester]:
        codes = list(set(codes))
        if not codes:
            return {}
        rows = await self.db.scalars(select(Semester).where(Semester.code.in_(codes)))
        return {s.code: s for s in rows}

    def search(self, q: str | None) -> Select[Any]:
        stmt = select(Semester).order_by(Semester.start_date.desc())
        if q:
            stmt = stmt.where(
                or_(
                    func.lower(Semester.code).like(_like(q)),
                    func.lower(Semester.name).like(_like(q)),
                )
            )
        return stmt

    async def current(self, *, for_update: bool = False) -> Semester | None:
        stmt = select(Semester).where(Semester.is_current.is_(True))
        if for_update:
            stmt = stmt.with_for_update()
        return await self.db.scalar(stmt)

    async def has_offerings(self, semester_id: uuid.UUID) -> bool:
        return bool(
            await self.db.scalar(select(exists().where(CourseOffering.semester_id == semester_id)))
        )


class CourseRepository(_Repo[Course]):
    model = Course
    not_found_code = "course_not_found"

    async def by_codes(self, codes: Iterable[str]) -> dict[str, Course]:
        codes = list(set(codes))
        if not codes:
            return {}
        rows = await self.db.scalars(select(Course).where(Course.code.in_(codes)))
        return {c.code: c for c in rows}

    def search(
        self, *, q: str | None, department_id: uuid.UUID | None, active: bool | None
    ) -> Select[Any]:
        stmt = select(Course).order_by(Course.code)
        if q:
            stmt = stmt.where(
                or_(func.lower(Course.code).like(_like(q)), func.lower(Course.name).like(_like(q)))
            )
        if department_id:
            stmt = stmt.where(Course.department_id == department_id)
        if active is not None:
            stmt = stmt.where(Course.is_active == active)
        return stmt

    async def offering_counts(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not ids:
            return {}
        rows = await self.db.execute(
            select(CourseOffering.course_id, func.count())
            .where(CourseOffering.course_id.in_(ids))
            .group_by(CourseOffering.course_id)
        )
        return {cid: int(n) for cid, n in rows.all()}


class OfferingRepository(_Repo[CourseOffering]):
    model = CourseOffering
    not_found_code = "offering_not_found"

    async def for_pair(self, course_id: uuid.UUID, semester_id: uuid.UUID) -> CourseOffering | None:
        return await self.db.scalar(
            select(CourseOffering).where(
                CourseOffering.course_id == course_id, CourseOffering.semester_id == semester_id
            )
        )

    async def for_pairs(
        self, pairs: Iterable[tuple[uuid.UUID, uuid.UUID]]
    ) -> dict[tuple[uuid.UUID, uuid.UUID], CourseOffering]:
        pairs = list(set(pairs))
        if not pairs:
            return {}
        course_ids = {c for c, _ in pairs}
        semester_ids = {s for _, s in pairs}
        rows = await self.db.scalars(
            select(CourseOffering).where(
                CourseOffering.course_id.in_(course_ids),
                CourseOffering.semester_id.in_(semester_ids),
            )
        )
        return {(o.course_id, o.semester_id): o for o in rows}

    def search(
        self,
        *,
        q: str | None = None,
        semester_id: uuid.UUID | None = None,
        course_id: uuid.UUID | None = None,
        department_id: uuid.UUID | None = None,
        professor_id: uuid.UUID | None = None,
        student_id: uuid.UUID | None = None,
        active: bool | None = None,
        current_only: bool = False,
    ) -> Select[Any]:
        stmt = (
            select(CourseOffering)
            .join(CourseOffering.course)
            .join(CourseOffering.semester)
            .order_by(Semester.start_date.desc(), Course.code)
        )
        if q:
            stmt = stmt.where(
                or_(func.lower(Course.code).like(_like(q)), func.lower(Course.name).like(_like(q)))
            )
        if semester_id:
            stmt = stmt.where(CourseOffering.semester_id == semester_id)
        if current_only:
            stmt = stmt.where(Semester.is_current.is_(True))
        if course_id:
            stmt = stmt.where(CourseOffering.course_id == course_id)
        if department_id:
            stmt = stmt.where(Course.department_id == department_id)
        if active is not None:
            stmt = stmt.where(CourseOffering.is_active == active)
        if professor_id:
            stmt = stmt.where(
                exists().where(
                    OfferingProfessor.offering_id == CourseOffering.id,
                    OfferingProfessor.professor_id == professor_id,
                )
            )
        if student_id:
            stmt = stmt.where(
                exists().where(
                    Enrollment.offering_id == CourseOffering.id, Enrollment.student_id == student_id
                )
            )
        return stmt

    async def many(self, ids: list[uuid.UUID]) -> list[CourseOffering]:
        if not ids:
            return []
        return list(await self.db.scalars(select(CourseOffering).where(CourseOffering.id.in_(ids))))

    async def enrolled_counts(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not ids:
            return {}
        rows = await self.db.execute(
            select(Enrollment.offering_id, func.count())
            .where(Enrollment.offering_id.in_(ids))
            .group_by(Enrollment.offering_id)
        )
        return {oid: int(n) for oid, n in rows.all()}


class EnrollmentRepository(_Repo[Enrollment]):
    model = Enrollment

    def for_offering(self, offering_id: uuid.UUID) -> Select[Any]:
        return (
            select(Enrollment)
            .where(Enrollment.offering_id == offering_id)
            .order_by(Enrollment.enrolled_at, Enrollment.student_id)
        )

    async def existing(
        self, offering_id: uuid.UUID, student_ids: Iterable[uuid.UUID]
    ) -> set[uuid.UUID]:
        ids = list(set(student_ids))
        if not ids:
            return set()
        rows = await self.db.scalars(
            select(Enrollment.student_id).where(
                Enrollment.offering_id == offering_id, Enrollment.student_id.in_(ids)
            )
        )
        return set(rows)

    async def existing_pairs(
        self, pairs: Iterable[tuple[uuid.UUID, uuid.UUID]]
    ) -> set[tuple[uuid.UUID, uuid.UUID]]:
        pairs = list(set(pairs))
        if not pairs:
            return set()
        offering_ids = {o for o, _ in pairs}
        rows = await self.db.execute(
            select(Enrollment.offering_id, Enrollment.student_id).where(
                Enrollment.offering_id.in_(offering_ids)
            )
        )
        return {(o, s) for o, s in rows.all()} & set(pairs)

    async def get_pair(self, offering_id: uuid.UUID, student_id: uuid.UUID) -> Enrollment | None:
        return await self.db.scalar(
            select(Enrollment).where(
                Enrollment.offering_id == offering_id, Enrollment.student_id == student_id
            )
        )

    async def offering_ids_for(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        return list(
            await self.db.scalars(
                select(Enrollment.offering_id).where(Enrollment.student_id == student_id)
            )
        )

    async def roster(self, offering_id: uuid.UUID) -> list[uuid.UUID]:
        return list(
            await self.db.scalars(
                select(Enrollment.student_id).where(Enrollment.offering_id == offering_id)
            )
        )


class ProfileRepository(_Repo[AcademicProfile]):
    model = AcademicProfile
    not_found_code = "profile_not_found"

    async def get(self, id_: uuid.UUID, *, for_update: bool = False) -> AcademicProfile | None:
        stmt = select(AcademicProfile).where(AcademicProfile.user_id == id_)
        if for_update:
            stmt = stmt.with_for_update(of=AcademicProfile)
        return await self.db.scalar(stmt)

    async def many(self, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, AcademicProfile]:
        ids = list(set(ids))
        if not ids:
            return {}
        rows = await self.db.scalars(
            select(AcademicProfile).where(AcademicProfile.user_id.in_(ids))
        )
        return {p.user_id: p for p in rows}

    async def by_emails(self, emails: Iterable[str]) -> dict[str, AcademicProfile]:
        emails = list({e.lower() for e in emails})
        if not emails:
            return {}
        rows = await self.db.scalars(
            select(AcademicProfile).where(AcademicProfile.email.in_(emails))
        )
        return {p.email: p for p in rows}

    async def by_roll_nos(self, roll_nos: Iterable[str]) -> dict[str, AcademicProfile]:
        roll_nos = list(set(roll_nos))
        if not roll_nos:
            return {}
        rows = await self.db.scalars(
            select(AcademicProfile).where(AcademicProfile.roll_no.in_(roll_nos))
        )
        return {p.roll_no: p for p in rows if p.roll_no}

    async def by_roll_nos_ci(self, roll_nos: Iterable[str]) -> dict[str, AcademicProfile]:
        """Like by_roll_nos, but trimmed and case-insensitive; keys are upper-cased."""
        wanted = list({r.strip().upper() for r in roll_nos if r.strip()})
        if not wanted:
            return {}
        rows = await self.db.scalars(
            select(AcademicProfile).where(func.upper(AcademicProfile.roll_no).in_(wanted))
        )
        return {p.roll_no.upper(): p for p in rows if p.roll_no}

    def search(
        self,
        *,
        role: Role | None,
        department_id: uuid.UUID | None,
        program: Program | None,
        batch_year: int | None,
        q: str | None,
    ) -> Select[Any]:
        stmt = select(AcademicProfile).order_by(AcademicProfile.role, AcademicProfile.email)
        if role:
            stmt = stmt.where(AcademicProfile.role == role)
        if department_id:
            stmt = stmt.where(AcademicProfile.department_id == department_id)
        if program:
            stmt = stmt.where(AcademicProfile.program == program)
        if batch_year:
            stmt = stmt.where(AcademicProfile.batch_year == batch_year)
        if q:
            stmt = stmt.where(
                or_(
                    AcademicProfile.email.like(_like(q)),
                    func.lower(AcademicProfile.roll_no).like(_like(q)),
                )
            )
        return stmt

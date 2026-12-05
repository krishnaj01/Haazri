"""Course offerings (course x semester), their professors and enrolled students."""

import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CourseOffering, Enrollment, EnrollmentSource, OfferingProfessor
from app.repositories.academic import (
    CourseRepository,
    EnrollmentRepository,
    OfferingRepository,
    ProfileRepository,
    SemesterRepository,
)
from app.schemas.offering import (
    EnrollmentOut,
    EnrollResult,
    OfferingBrief,
    OfferingCreate,
    OfferingOut,
    OfferingProfessorOut,
    OfferingProfessorsSet,
    OfferingUpdate,
    StudentBrief,
)
from app.services.audit import audit
from app.services.clients import AuthDirectory, SessionDirectory
from common.audit import AuditEventType
from common.errors import BadRequest, Conflict, NotFound
from common.pagination import PageParams
from common.security.deps import CurrentUser
from common.security.rbac import Role, UserStatus


def brief(o: CourseOffering) -> OfferingBrief:
    primary = next((p.professor_id for p in o.professors if p.is_primary), None)
    return OfferingBrief(
        id=o.id,
        course_code=o.course.code,
        course_name=o.course.name,
        semester_code=o.semester.code,
        semester_name=o.semester.name,
        is_active=o.is_active and o.course.is_active,
        professor_ids=[p.professor_id for p in o.professors],
        primary_professor_id=primary,
        attendance_threshold=o.attendance_threshold,
    )


class OfferingService:
    def __init__(
        self, db: AsyncSession, auth: AuthDirectory, sessions: SessionDirectory | None = None
    ) -> None:
        self.db = db
        self.auth = auth
        self.sessions = sessions
        self.offerings = OfferingRepository(db)
        self.courses = CourseRepository(db)
        self.semesters = SemesterRepository(db)
        self.enrollments = EnrollmentRepository(db)
        self.profiles = ProfileRepository(db)

    # ---- output -------------------------------------------------------------------------
    async def to_out(self, offerings: list[CourseOffering]) -> list[OfferingOut]:
        prof_ids = [p.professor_id for o in offerings for p in o.professors]
        people = await self.auth.lookup(prof_ids)
        counts = await self.offerings.enrolled_counts([o.id for o in offerings])
        out: list[OfferingOut] = []
        for o in offerings:
            profs = [
                OfferingProfessorOut(
                    id=p.professor_id,
                    name=people.get(p.professor_id, {}).get("name", "Unknown"),
                    email=people.get(p.professor_id, {}).get("email", ""),
                    avatar_url=people.get(p.professor_id, {}).get("avatar_url"),
                    is_primary=p.is_primary,
                )
                for p in sorted(o.professors, key=lambda p: not p.is_primary)
            ]
            out.append(
                OfferingOut.model_validate(
                    {
                        "id": o.id,
                        "course": o.course,
                        "semester": o.semester,
                        "is_active": o.is_active,
                        "attendance_threshold": o.attendance_threshold,
                        "professors": profs,
                        "enrolled_count": counts.get(o.id, 0),
                        "created_at": o.created_at,
                    }
                )
            )
        return out

    # ---- visibility ---------------------------------------------------------------------
    @staticmethod
    def _teaches(o: CourseOffering, user_id: uuid.UUID) -> bool:
        return any(p.professor_id == user_id for p in o.professors)

    async def get_visible(self, actor: CurrentUser, offering_id: uuid.UUID) -> CourseOffering:
        """Admins see all; professors only what they teach; students only what they take."""
        o = await self.offerings.get(offering_id)
        visible = o is not None and (
            actor.role == Role.ADMIN
            or (actor.role == Role.PROFESSOR and self._teaches(o, actor.id))
            or (
                actor.role == Role.STUDENT
                and await self.enrollments.get_pair(offering_id, actor.id) is not None
            )
        )
        if not visible or o is None:
            raise NotFound("Course offering not found", code="offering_not_found")
        return o

    async def list_visible(
        self, actor: CurrentUser, params: PageParams, **filters: Any
    ) -> tuple[list[CourseOffering], int]:
        if actor.role == Role.PROFESSOR:
            filters["professor_id"] = actor.id
        elif actor.role == Role.STUDENT:
            filters["professor_id"] = None
            filters["student_id"] = actor.id
        return await self.offerings.page(self.offerings.search(**filters), params)

    # ---- validation ---------------------------------------------------------------------
    async def _check_professors(self, ids: list[uuid.UUID]) -> None:
        people = await self.auth.lookup(ids)
        bad = [
            str(i)
            for i in ids
            if people.get(i, {}).get("role") != Role.PROFESSOR
            or people.get(i, {}).get("status") != UserStatus.ACTIVE
        ]
        if bad:
            raise BadRequest(
                "Every assignee must be an active professor",
                code="invalid_professor",
                details={"professor_ids": bad},
            )

    @staticmethod
    def _assign(o: CourseOffering, ids: list[uuid.UUID], primary: uuid.UUID | None) -> None:
        primary = primary or ids[0]
        o.professors = [
            OfferingProfessor(professor_id=pid, is_primary=pid == primary) for pid in ids
        ]

    # ---- admin mutations ----------------------------------------------------------------
    async def create(self, actor: CurrentUser, body: OfferingCreate) -> CourseOffering:
        course = await self.courses.get(body.course_id)
        if course is None:
            raise BadRequest("Course not found", code="invalid_course")
        if not course.is_active:
            raise Conflict("Course is inactive", code="course_inactive")
        if await self.semesters.get(body.semester_id) is None:
            raise BadRequest("Semester not found", code="invalid_semester")
        if await self.offerings.for_pair(body.course_id, body.semester_id):
            raise Conflict(
                "This course is already offered in that semester", code="offering_exists"
            )
        await self._check_professors(body.professor_ids)
        o = CourseOffering(
            course_id=body.course_id,
            semester_id=body.semester_id,
            attendance_threshold=body.attendance_threshold,
        )
        self._assign(o, body.professor_ids, body.primary_professor_id)
        self.offerings.add(o)
        await self.db.flush()
        audit(
            self.db,
            actor,
            AuditEventType.OFFERING_CREATED,
            "offering",
            o.id,
            course_id=str(body.course_id),
            semester_id=str(body.semester_id),
            professor_ids=[str(p) for p in body.professor_ids],
            attendance_threshold=body.attendance_threshold,
        )
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "This course is already offered in that semester", code="offering_exists"
            ) from exc
        return await self.offerings.get_or_404(o.id)

    async def set_professors(
        self, actor: CurrentUser, offering_id: uuid.UUID, body: OfferingProfessorsSet
    ) -> CourseOffering:
        o = await self.offerings.get_or_404(offering_id, for_update=True)
        await self._check_professors(body.professor_ids)
        await replace_professors(self.db, o, body.professor_ids, body.primary_professor_id)
        await self.db.flush()
        audit(
            self.db,
            actor,
            AuditEventType.OFFERING_PROFESSORS_SET,
            "offering",
            o.id,
            professor_ids=[str(p) for p in body.professor_ids],
            primary=str(body.primary_professor_id or body.professor_ids[0]),
        )
        await self.db.commit()
        self.db.expunge(o)
        return await self.offerings.get_or_404(o.id)

    async def update(
        self, actor: CurrentUser, offering_id: uuid.UUID, body: OfferingUpdate
    ) -> CourseOffering:
        o = await self.offerings.get_or_404(offering_id, for_update=True)
        if body.is_active is not None:
            o.is_active = body.is_active
        if "attendance_threshold" in body.model_fields_set:
            o.attendance_threshold = body.attendance_threshold
        audit(
            self.db,
            actor,
            AuditEventType.OFFERING_UPDATED,
            "offering",
            o.id,
            is_active=o.is_active,
            attendance_threshold=o.attendance_threshold,
        )
        await self.db.commit()
        return o

    async def delete(self, actor: CurrentUser, offering_id: uuid.UUID) -> None:
        o = await self.offerings.get_or_404(offering_id, for_update=True)
        if self.sessions and await self.sessions.lecture_count(offering_id):
            raise Conflict(
                "Lectures were held for this offering; deactivate it instead",
                code="offering_has_lectures",
            )
        audit(
            self.db,
            actor,
            AuditEventType.OFFERING_DELETED,
            "offering",
            o.id,
            course=o.course.code,
            semester=o.semester.code,
        )
        await self.db.delete(o)
        await self.db.commit()

    # ---- enrollments --------------------------------------------------------------------
    async def roster_page(
        self, actor: CurrentUser, offering_id: uuid.UUID, params: PageParams
    ) -> tuple[list[EnrollmentOut], int]:
        o = await self.get_visible(actor, offering_id)
        if actor.role == Role.STUDENT:  # defence in depth; the route also requires a permission
            raise NotFound("Course offering not found", code="offering_not_found")
        rows, total = await self.enrollments.page(self.enrollments.for_offering(o.id), params)
        ids = [r.student_id for r in rows]
        profiles = await self.profiles.many(ids)
        people = await self.auth.lookup(ids)  # names always come from auth (Google)
        items = []
        for r in rows:
            p = profiles.get(r.student_id)
            person: dict[str, Any] = people.get(r.student_id, {})
            items.append(
                EnrollmentOut(
                    student_id=r.student_id,
                    name=person.get("name", "Unknown"),
                    email=person.get("email", ""),
                    avatar_url=person.get("avatar_url"),
                    source=r.source,
                    enrolled_at=r.enrolled_at,
                    profile=StudentBrief.model_validate(p) if p else None,
                )
            )
        return items, total

    async def enroll(
        self,
        actor: CurrentUser,
        offering_id: uuid.UUID,
        student_ids: list[uuid.UUID],
        source: EnrollmentSource = EnrollmentSource.MANUAL,
    ) -> EnrollResult:
        o = await self.offerings.get_or_404(offering_id, for_update=True)
        ids = list(dict.fromkeys(student_ids))
        people = await self.auth.lookup(ids)
        bad = [str(i) for i in ids if people.get(i, {}).get("role") != Role.STUDENT]
        if bad:
            raise BadRequest(
                "Only students can be enrolled",
                code="invalid_student",
                details={"student_ids": bad},
            )
        already = await self.enrollments.existing(o.id, ids)
        new = [i for i in ids if i not in already]
        for sid in new:
            self.db.add(
                Enrollment(offering_id=o.id, student_id=sid, source=source, enrolled_by=actor.id)
            )
        if new:
            audit(
                self.db,
                actor,
                AuditEventType.ENROLLMENT_ADDED,
                "offering",
                o.id,
                student_ids=[str(s) for s in new],
                source=source.value,
            )
        await self.db.commit()
        return EnrollResult(added=len(new), already_enrolled=len(already))

    async def unenroll(
        self, actor: CurrentUser, offering_id: uuid.UUID, student_id: uuid.UUID
    ) -> None:
        await self.offerings.get_or_404(offering_id)
        row = await self.enrollments.get_pair(offering_id, student_id)
        if row is None:
            raise NotFound("Student is not enrolled", code="enrollment_not_found")
        audit(
            self.db,
            actor,
            AuditEventType.ENROLLMENT_REMOVED,
            "offering",
            offering_id,
            student_id=str(student_id),
        )
        await self.db.delete(row)
        await self.db.commit()


async def replace_professors(
    db: AsyncSession, o: CourseOffering, ids: list[uuid.UUID], primary: uuid.UUID | None
) -> None:
    """Delete the old mapping before inserting the new one (one-primary unique index)."""
    if o.professors:
        o.professors.clear()
        await db.flush()
    OfferingService._assign(o, ids, primary)

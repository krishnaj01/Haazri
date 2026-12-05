"""Import kinds: departments, semesters, courses, offerings, people, enrollments.

Imports only ever *add*: a row whose unique key already exists is skipped, never updated.
"""

import re
import uuid
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator
from sqlalchemy import update

from app.models import (
    AcademicProfile,
    Course,
    CourseOffering,
    Department,
    Enrollment,
    EnrollmentSource,
    OfferingProfessor,
    Semester,
)
from app.repositories.academic import (
    CourseRepository,
    DepartmentRepository,
    EnrollmentRepository,
    OfferingRepository,
    ProfileRepository,
    SemesterRepository,
)
from app.schemas.common import Code, ShortCode, Text
from app.services.imports.framework import Column, Errors, Importer, Outcome, insert_ignore
from common.errors import Conflict
from common.security.rbac import Role, UserStatus

EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v):
        raise ValueError("not a valid email address")
    return v


def _emails(v: Any) -> list[str]:
    items = v if isinstance(v, list) else re.split(r"[;,]", str(v))
    out = list(dict.fromkeys(_email(str(i)) for i in items if str(i).strip()))
    if not out:
        raise ValueError("at least one email is required")
    return out


def _upper(v: Any) -> Any:
    return v.strip().upper() if isinstance(v, str) else v


def _str(v: Any) -> Any:
    return str(v) if isinstance(v, int | float) and not isinstance(v, bool) else v


def _roll(v: str) -> str:
    v = v.strip().upper()
    if not re.fullmatch(r"[A-Z0-9\-/]{1,32}", v):
        raise ValueError("use letters, digits, '-' or '/' (max 32)")
    return v


Email = Annotated[str, AfterValidator(_email)]
RollNo = Annotated[str, BeforeValidator(_str), AfterValidator(_roll)]
# Checked against `institution.programs` in StudentsImporter._extra_checks.
ProgramIn = Annotated[str, BeforeValidator(_upper), Field(min_length=1, max_length=24)]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _dupes(rows: list[tuple[int, Any]], key: Any, column: str, errors: Errors) -> None:
    """Report every row whose key repeats an earlier row of the same file."""
    seen: dict[Any, int] = {}
    for n, r in rows:
        k = key(r)
        if k is None:
            continue
        if k in seen:
            errors.add(n, column, k if isinstance(k, str) else None, f"Duplicate of row {seen[k]}")
        else:
            seen[k] = n


def account_problem(user: dict[str, Any] | None, role: Role) -> str | None:
    """Exact reason an account cannot be used in the given role, or None if it can."""
    want = role.value.lower()
    if user is None:
        return f"No account with this email — upload the {want} first"
    if user.get("role") != role:
        have = (user.get("role") or "unregistered user").lower()
        return f"This account is a {have}, not a {want}"
    if user.get("status") != UserStatus.ACTIVE:
        return f"The {want}'s account is {str(user.get('status')).lower().replace('_', ' ')}"
    return None


def _record(inserted: list[Any], keyed: dict[Any, int], out: Outcome) -> None:
    """Rows the database accepted are created; the rest lost a unique-key race → skipped."""
    got = {tuple(r) if len(r) > 1 else r[0] for r in inserted}
    for key, n in keyed.items():
        if key in got:
            out.created.append(n)
        else:
            out.skip(n, "Already exists")


# ---- departments ------------------------------------------------------------------------
class DepartmentRow(Row):
    code: ShortCode
    name: Text


class DepartmentsImporter(Importer[DepartmentRow]):
    kind = "departments"
    title = "Departments"
    description = "Add departments. Codes that already exist are skipped."
    columns = [
        Column("code", True, "Short unique code", "CSE"),
        Column("name", True, "Full name", "Computer Science and Engineering"),
    ]
    row_model = DepartmentRow

    async def check(
        self, rows: list[tuple[int, DepartmentRow]], errors: Errors, out: Outcome
    ) -> Any:
        _dupes(rows, lambda r: r.code, "code", errors)
        existing = await DepartmentRepository(self.db).by_codes(r.code for _, r in rows)
        new = []
        for n, r in errors.ok(rows):
            if r.code in existing:
                out.skip(n, f"Department {r.code} already exists")
            else:
                new.append((n, r))
        return new

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(n for n, _ in plan)

    async def apply(self, plan: Any, out: Outcome) -> None:
        inserted = await insert_ignore(
            self.db,
            Department,
            [{"id": uuid.uuid4(), "code": r.code, "name": r.name} for _, r in plan],
            Department.code,
        )
        _record(inserted, {r.code: n for n, r in plan}, out)


# ---- semesters --------------------------------------------------------------------------
class SemesterRow(Row):
    code: Code
    name: Text
    start_date: date
    end_date: date
    is_current: bool = False

    @model_validator(mode="after")
    def _dates(self) -> "SemesterRow":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self


class SemestersImporter(Importer[SemesterRow]):
    kind = "semesters"
    title = "Semesters"
    description = "Add semesters. At most one row may be current; existing codes are skipped."
    columns = [
        Column("code", True, "Unique code", "2026-MONSOON"),
        Column("name", True, "Display name", "Monsoon 2026"),
        Column("start_date", True, "YYYY-MM-DD", "2026-07-20"),
        Column("end_date", True, "YYYY-MM-DD", "2026-11-30"),
        Column("is_current", False, "true/false (default false)", "true"),
    ]
    row_model = SemesterRow

    async def check(self, rows: list[tuple[int, SemesterRow]], errors: Errors, out: Outcome) -> Any:
        _dupes(rows, lambda r: r.code, "code", errors)
        current = [n for n, r in rows if r.is_current]
        for n in current[1:]:
            errors.add(
                n, "is_current", "true", f"Only one semester can be current (row {current[0]})"
            )
        existing = await SemesterRepository(self.db).by_codes(r.code for _, r in rows)
        new = []
        for n, r in errors.ok(rows):
            if r.code in existing:
                out.skip(n, f"Semester {r.code} already exists")
            else:
                new.append((n, r))
        return new

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(n for n, _ in plan)

    async def apply(self, plan: Any, out: Outcome) -> None:
        inserted = await insert_ignore(
            self.db,
            Semester,
            [
                {
                    "id": uuid.uuid4(),
                    "code": r.code,
                    "name": r.name,
                    "start_date": r.start_date,
                    "end_date": r.end_date,
                    "is_current": False,
                }
                for _, r in plan
            ],
            Semester.code,
        )
        _record(inserted, {r.code: n for n, r in plan}, out)
        made = {code for (code,) in inserted}
        new_current = next((r.code for _, r in plan if r.is_current and r.code in made), None)
        if new_current:
            await self.db.execute(
                update(Semester).where(Semester.is_current.is_(True)).values(is_current=False)
            )
            await self.db.execute(
                update(Semester).where(Semester.code == new_current).values(is_current=True)
            )


# ---- course catalog ---------------------------------------------------------------------
class CourseRow(Row):
    code: Code
    name: Text
    department_code: ShortCode | None = None
    credits: int | None = Field(default=None, ge=0, le=40)


class CoursesImporter(Importer[CourseRow]):
    kind = "courses"
    title = "Course catalog"
    description = "Add catalog courses. Codes that already exist are skipped."
    columns = [
        Column("code", True, "Unique course code", "CS301"),
        Column("name", True, "Course name", "Distributed Systems"),
        Column("department_code", False, "An existing department code", "CSE"),
        Column("credits", False, "Whole number 0-40", "4"),
    ]
    row_model = CourseRow

    async def check(self, rows: list[tuple[int, CourseRow]], errors: Errors, out: Outcome) -> Any:
        _dupes(rows, lambda r: r.code, "code", errors)
        depts = await DepartmentRepository(self.db).by_codes(
            r.department_code for _, r in rows if r.department_code
        )
        for n, r in rows:
            if r.department_code and r.department_code not in depts:
                errors.add(n, "department_code", r.department_code, "Unknown department")
        existing = await CourseRepository(self.db).by_codes(r.code for _, r in rows)
        new = []
        for n, r in errors.ok(rows):
            if r.code in existing:
                out.skip(n, f"Course {r.code} already exists")
            else:
                new.append((n, r, depts.get(r.department_code) if r.department_code else None))
        return new

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(n for n, *_ in plan)

    async def apply(self, plan: Any, out: Outcome) -> None:
        inserted = await insert_ignore(
            self.db,
            Course,
            [
                {
                    "id": uuid.uuid4(),
                    "code": r.code,
                    "name": r.name,
                    "credits": r.credits,
                    "department_id": d.id if d else None,
                    "is_active": True,
                }
                for _, r, d in plan
            ],
            Course.code,
        )
        _record(inserted, {r.code: n for n, r, _ in plan}, out)


# ---- offerings --------------------------------------------------------------------------
class OfferingRow(Row):
    course_code: Code
    semester_code: Code
    professor_emails: Annotated[list[str], BeforeValidator(_emails)]
    primary_professor_email: Email | None = None
    is_active: bool = True
    attendance_threshold: float | None = Field(default=None, gt=0, le=100)

    @model_validator(mode="after")
    def _primary(self) -> "OfferingRow":
        if len(self.professor_emails) > 10:
            raise ValueError("at most 10 professors per offering")
        if (
            self.primary_professor_email
            and self.primary_professor_email not in self.professor_emails
        ):
            raise ValueError("primary_professor_email must be one of professor_emails")
        return self


@dataclass
class _NewOffering:
    row: int
    course_id: uuid.UUID
    semester_id: uuid.UUID
    is_active: bool
    professors: list[uuid.UUID]
    primary: uuid.UUID
    threshold: float | None


class OfferingsImporter(Importer[OfferingRow]):
    kind = "offerings"
    title = "Course offerings"
    description = (
        "Offer catalog courses in a semester and map their professors. Professors must already "
        "exist (upload them first). A course already offered in that semester is skipped — "
        "change its professors from the Offerings page."
    )
    columns = [
        Column("course_code", True, "Catalog course code", "CS301"),
        Column("semester_code", True, "Semester code", "2026-MONSOON"),
        Column(
            "professor_emails",
            True,
            "One or more, separated by ';'",
            "a@{domain};b@{domain}",
        ),
        Column("primary_professor_email", False, "Defaults to the first email", "a@{domain}"),
        Column("is_active", False, "true/false (default true)", "true"),
        Column("attendance_threshold", False, "Required attendance %; empty = the global one", ""),
    ]
    row_model = OfferingRow

    async def check(self, rows: list[tuple[int, OfferingRow]], errors: Errors, out: Outcome) -> Any:
        _dupes(rows, lambda r: (r.course_code, r.semester_code), "course_code", errors)
        courses = await CourseRepository(self.db).by_codes(r.course_code for _, r in rows)
        semesters = await SemesterRepository(self.db).by_codes(r.semester_code for _, r in rows)
        people = await self.ctx.auth.by_emails(
            sorted({e for _, r in rows for e in r.professor_emails})
        )
        profs = {
            e: uuid.UUID(u["id"])
            for e, u in people.items()
            if account_problem(u, Role.PROFESSOR) is None
        }
        for n, r in rows:
            course = courses.get(r.course_code)
            if course is None:
                errors.add(n, "course_code", r.course_code, "Unknown course")
            elif not course.is_active:
                errors.add(n, "course_code", r.course_code, "Course is inactive")
            if r.semester_code not in semesters:
                errors.add(n, "semester_code", r.semester_code, "Unknown semester")
            for e in r.professor_emails:
                if problem := account_problem(people.get(e), Role.PROFESSOR):
                    errors.add(n, "professor_emails", e, problem)
        ok = errors.ok(rows)
        existing = await OfferingRepository(self.db).for_pairs(
            (courses[r.course_code].id, semesters[r.semester_code].id) for _, r in ok
        )
        new = []
        for n, r in ok:
            key = (courses[r.course_code].id, semesters[r.semester_code].id)
            if key in existing:
                out.skip(n, f"{r.course_code} is already offered in {r.semester_code}")
                continue
            ids = [profs[e] for e in r.professor_emails]
            primary = profs[r.primary_professor_email or r.professor_emails[0]]
            new.append(_NewOffering(n, *key, r.is_active, ids, primary, r.attendance_threshold))
        return new

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(o.row for o in plan)

    async def apply(self, plan: Any, out: Outcome) -> None:
        ids = {o.row: uuid.uuid4() for o in plan}
        inserted = await insert_ignore(
            self.db,
            CourseOffering,
            [
                {
                    "id": ids[o.row],
                    "course_id": o.course_id,
                    "semester_id": o.semester_id,
                    "is_active": o.is_active,
                    "attendance_threshold": o.threshold,
                }
                for o in plan
            ],
            CourseOffering.id,
        )
        made = {i for (i,) in inserted}
        _record([(i,) for i in made], {ids[o.row]: o.row for o in plan}, out)
        await insert_ignore(
            self.db,
            OfferingProfessor,
            [
                {"offering_id": ids[o.row], "professor_id": p, "is_primary": p == o.primary}
                for o in plan
                if ids[o.row] in made
                for p in o.professors
            ],
        )


# ---- people (students, professors) ------------------------------------------------------
class StudentRow(Row):
    email: Email
    roll_no: RollNo
    department_code: ShortCode
    program: ProgramIn
    batch_year: int = Field(ge=1990, le=2100)


class ProfessorRow(Row):
    email: Email
    department_code: ShortCode
    designation: Annotated[str, Field(min_length=1, max_length=100)] | None = None


class _PeopleImporter(Importer[Any]):
    role: Role

    def _values(self, r: Any, depts: dict[str, Department]) -> dict[str, Any]:
        raise NotImplementedError

    async def _extra_checks(self, rows: list[tuple[int, Any]], errors: Errors) -> None:
        return None

    def _actor(self) -> dict[str, str]:
        return {"actor_id": str(self.ctx.actor.id), "actor_role": str(self.ctx.actor.role)}

    def _accounts(self, rows: list[tuple[int, Any]]) -> list[dict[str, str]]:
        return [{"email": r.email, "role": self.role.value} for _, r in rows]

    async def check(self, rows: list[tuple[int, Any]], errors: Errors, out: Outcome) -> Any:
        _dupes(rows, lambda r: r.email, "email", errors)
        depts = await DepartmentRepository(self.db).by_codes(r.department_code for _, r in rows)
        profiles = await ProfileRepository(self.db).by_emails(r.email for _, r in rows)
        for n, r in rows:
            if r.department_code not in depts:
                errors.add(n, "department_code", r.department_code, "Unknown department")
        await self._extra_checks(rows, errors)

        candidates = []
        for n, r in errors.ok(rows):
            existing = profiles.get(r.email)
            if existing is None:
                candidates.append((n, r))
            elif existing.role != self.role:
                errors.add(
                    n, "email", r.email, f"Already on file as a {existing.role.value.lower()}"
                )
            else:
                out.skip(n, f"{r.email} is already on file")

        # Identity rules (domain, admins, role conflicts, blocked accounts) live in auth.
        if candidates:
            result = await self.ctx.auth.provision(
                self._accounts(candidates), self._actor(), dry_run=True
            )
            for e in result.get("errors", []):
                errors.add(candidates[e["index"]][0], "email", e["email"], e["message"])
        return errors.ok(candidates), depts

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(n for n, _ in plan[0])

    async def apply(self, plan: Any, out: Outcome) -> None:
        rows, depts = plan
        if not rows:
            return
        result = await self.ctx.auth.provision(self._accounts(rows), self._actor(), dry_run=False)
        if not result.get("committed"):
            raise Conflict("Accounts changed during the import; please retry", code="import_race")
        ids = {res["email"]: uuid.UUID(res["id"]) for res in result["results"]}
        inserted = await insert_ignore(
            self.db,
            AcademicProfile,
            [
                {
                    "user_id": ids[r.email],
                    "email": r.email,
                    "role": self.role,
                    **self._values(r, depts),
                }
                for _, r in rows
            ],
            AcademicProfile.email,
        )
        _record(inserted, {r.email: n for n, r in rows}, out)


class StudentsImporter(_PeopleImporter):
    kind = "students"
    title = "Students"
    description = (
        "Add students by institute email with their academic data. Their name and photo come "
        "from Google when they first sign in (no role picker). Emails already on file are skipped."
    )
    columns = [
        Column("email", True, "Institute email", "rahul@{domain}"),
        Column("roll_no", True, "Unique roll number", "12340001"),
        Column("department_code", True, "Department (= branch), e.g. CSE", "CSE"),
        Column("program", True, "One of {programs}", "{program}"),
        Column("batch_year", True, "Year of admission", "2024"),
    ]
    row_model = StudentRow
    role = Role.STUDENT

    def _values(self, r: Any, depts: dict[str, Department]) -> dict[str, Any]:
        return {
            "department_id": depts[r.department_code].id,
            "roll_no": r.roll_no,
            "program": r.program,
            "batch_year": r.batch_year,
        }

    async def _extra_checks(self, rows: list[tuple[int, Any]], errors: Errors) -> None:
        inst = self.ctx.institution
        for n, r in rows:
            if r.program not in inst.program_codes:
                errors.add(
                    n, "program", r.program, f"Unknown program; use {', '.join(inst.program_codes)}"
                )
            if not inst.roll_no_ok(r.roll_no):
                errors.add(n, "roll_no", r.roll_no, "Does not match the institute's roll no format")
        _dupes(rows, lambda r: r.roll_no, "roll_no", errors)
        owners = await ProfileRepository(self.db).by_roll_nos(r.roll_no for _, r in rows)
        for n, r in rows:
            owner = owners.get(r.roll_no)
            if owner and owner.email != r.email:
                errors.add(n, "roll_no", r.roll_no, f"Already assigned to {owner.email}")


class ProfessorsImporter(_PeopleImporter):
    kind = "professors"
    title = "Professors"
    description = (
        "Add professors by institute email with their department. Their name comes from Google "
        "at sign-in; they are active immediately, without approval. Emails already on file are "
        "skipped."
    )
    columns = [
        Column("email", True, "Institute email", "prof.mehta@{domain}"),
        Column("department_code", True, "An existing department code", "CSE"),
        Column("designation", False, "e.g. Assistant Professor", "Associate Professor"),
    ]
    row_model = ProfessorRow
    role = Role.PROFESSOR

    def _values(self, r: Any, depts: dict[str, Department]) -> dict[str, Any]:
        return {"department_id": depts[r.department_code].id, "designation": r.designation}


# ---- enrollments ------------------------------------------------------------------------
class EnrollmentRow(Row):
    semester_code: Code
    course_code: Code
    student_email: Email | None = None
    roll_no: RollNo | None = None

    @model_validator(mode="after")
    def _who(self) -> "EnrollmentRow":
        if not self.student_email and not self.roll_no:
            raise ValueError("give student_email or roll_no")
        return self


class EnrollmentsImporter(Importer[EnrollmentRow]):
    kind = "enrollments"
    title = "Enrollments"
    description = (
        "Enroll students in course offerings, identified by email or roll number. Students "
        "already enrolled are skipped."
    )
    columns = [
        Column("semester_code", True, "Semester code", "2026-MONSOON"),
        Column("course_code", True, "Catalog course code", "CS301"),
        Column("student_email", False, "Student email (or give roll_no)", "rahul@{domain}"),
        Column("roll_no", False, "Student roll number (or give email)", "12340001"),
    ]
    row_model = EnrollmentRow

    async def check(
        self, rows: list[tuple[int, EnrollmentRow]], errors: Errors, out: Outcome
    ) -> Any:
        courses = await CourseRepository(self.db).by_codes(r.course_code for _, r in rows)
        semesters = await SemesterRepository(self.db).by_codes(r.semester_code for _, r in rows)
        offerings = await OfferingRepository(self.db).for_pairs(
            (courses[r.course_code].id, semesters[r.semester_code].id)
            for _, r in rows
            if r.course_code in courses and r.semester_code in semesters
        )
        profiles = ProfileRepository(self.db)
        by_roll = await profiles.by_roll_nos(r.roll_no for _, r in rows if r.roll_no)
        by_email = await profiles.by_emails(r.student_email for _, r in rows if r.student_email)
        unknown = sorted(
            {
                r.student_email
                for _, r in rows
                if r.student_email and r.student_email not in by_email
            }
        )
        accounts = await self.ctx.auth.by_emails(unknown)

        resolved: list[tuple[int, tuple[uuid.UUID, uuid.UUID]]] = []
        for n, r in rows:
            course, sem = courses.get(r.course_code), semesters.get(r.semester_code)
            offering = offerings.get((course.id, sem.id)) if course and sem else None
            if course is None:
                errors.add(n, "course_code", r.course_code, "Unknown course")
            if sem is None:
                errors.add(n, "semester_code", r.semester_code, "Unknown semester")
            if course and sem and offering is None:
                errors.add(
                    n, "course_code", r.course_code, "Course is not offered in this semester"
                )
            elif offering is not None and not (offering.is_active and offering.course.is_active):
                errors.add(n, "course_code", r.course_code, "This course offering is inactive")

            student: uuid.UUID | None = None
            if r.roll_no:
                p = by_roll.get(r.roll_no)
                if p is None or p.role != Role.STUDENT:
                    errors.add(n, "roll_no", r.roll_no, "No student with this roll number")
                    continue
                if r.student_email and p.email != r.student_email:
                    errors.add(
                        n, "student_email", r.student_email, "Does not match the roll number"
                    )
                    continue
                student = p.user_id
            elif r.student_email:
                p = by_email.get(r.student_email)
                acc = accounts.get(r.student_email)
                if p is not None and p.role == Role.STUDENT:
                    student = p.user_id
                elif p is not None:
                    errors.add(
                        n,
                        "student_email",
                        r.student_email,
                        f"This person is a {p.role.value.lower()}, not a student",
                    )
                    continue
                elif (problem := account_problem(acc, Role.STUDENT)) is None and acc:
                    student = uuid.UUID(acc["id"])
                else:
                    errors.add(n, "student_email", r.student_email, problem or "No such student")
                    continue
            if offering and student:
                resolved.append((n, (offering.id, student)))

        _dupes(resolved, lambda pair: pair, "student_email", errors)
        ok = errors.ok(resolved)
        existing = await EnrollmentRepository(self.db).existing_pairs(pair for _, pair in ok)
        new = []
        for n, pair in ok:
            if pair in existing:
                out.skip(n, "Already enrolled")
            else:
                new.append((n, pair))
        return new

    def preview(self, plan: Any, out: Outcome) -> None:
        out.created.extend(n for n, _ in plan)

    async def apply(self, plan: Any, out: Outcome) -> None:
        source = EnrollmentSource(self.ctx.source)
        inserted = await insert_ignore(
            self.db,
            Enrollment,
            [
                {
                    "id": uuid.uuid4(),
                    "offering_id": o,
                    "student_id": s,
                    "source": source,
                    "enrolled_by": self.ctx.actor.id,
                }
                for _, (o, s) in plan
            ],
            Enrollment.offering_id,
            Enrollment.student_id,
        )
        _record(inserted, {pair: n for n, pair in plan}, out)


IMPORTERS: dict[str, type[Importer[Any]]] = {
    i.kind: i
    for i in (
        DepartmentsImporter,
        SemestersImporter,
        CoursesImporter,
        OfferingsImporter,
        ProfessorsImporter,
        StudentsImporter,
        EnrollmentsImporter,
    )
}

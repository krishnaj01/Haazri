import pytest
from sqlalchemy import func, select

from app.models import AcademicProfile, Course, Department, Enrollment
from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus

BASE = "/api/v1/academic/imports"


async def upload(client, headers, kind, text, *, dry_run=False):  # type: ignore[no-untyped-def]
    return await client.post(
        f"{BASE}/{kind}/csv",
        headers=headers,
        params={"dry_run": dry_run},
        files={"file": (f"{kind}.csv", text.encode(), "text/csv")},
    )


def errors_of(resp) -> list[tuple[int, str | None, str]]:  # type: ignore[no-untyped-def]
    """Row errors from a report (200) or a rejected file (422)."""
    if resp.status_code == 422:
        body = resp.json()["error"]
        assert body["code"] == "import_invalid"
        report = body["details"]
    else:
        assert resp.status_code == 200, resp.text
        report = resp.json()
    return [(e["row"], e["column"], e["message"]) for e in report["errors"]]


async def count(db, model) -> int:  # type: ignore[no-untyped-def]
    return int(await db.scalar(select(func.count()).select_from(model)))


class TestKindsAndTemplates:
    async def test_lists_kinds(self, client, world) -> None:
        kinds = (await client.get(BASE, headers=world.admin)).json()
        assert [k["kind"] for k in kinds] == [
            "departments",
            "semesters",
            "courses",
            "offerings",
            "professors",
            "students",
            "enrollments",
        ]

    @pytest.mark.parametrize("kind", ["departments", "students", "enrollments"])
    async def test_template(self, client, world, kind) -> None:
        resp = await client.get(f"{BASE}/{kind}/template", headers=world.admin)
        assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/csv")
        header, example = resp.text.strip().split("\n")
        assert header.split(",")[0] in {"code", "email", "semester_code"} and example

    async def test_unknown_kind(self, client, world) -> None:
        assert (await client.get(f"{BASE}/nope/template", headers=world.admin)).status_code == 404

    async def test_template_round_trips(self, client, world, db) -> None:
        # The example row in each template is itself valid input.
        template = (await client.get(f"{BASE}/departments/template", headers=world.admin)).text
        resp = await upload(client, world.admin, "departments", template)
        assert resp.status_code == 200 and resp.json()["created"] == 1


class TestFileShape:
    async def test_header_mismatch(self, client, world, db) -> None:
        resp = await upload(client, world.admin, "departments", "code,title\nCSE,x\n")
        assert errors_of(resp) == [
            (0, "name", "Required column is missing"),
            (0, "title", "Unknown column; expected: code, name"),
        ]

    async def test_header_case_and_bom(self, client, world, db) -> None:
        resp = await upload(client, world.admin, "departments", "﻿Code, Name\nCSE,CS\n")
        assert resp.status_code == 200 and await count(db, Department) == 1

    async def test_empty_and_header_only(self, client, world) -> None:
        assert errors_of(await upload(client, world.admin, "departments", "")) == [
            (0, None, "File is empty")
        ]
        assert errors_of(await upload(client, world.admin, "departments", "code,name\n\n")) == [
            (0, None, "No data rows found")
        ]

    async def test_ragged_row(self, client, world, db) -> None:
        resp = await upload(client, world.admin, "departments", "code,name\nCSE,CS,extra\nEE,EE\n")
        assert errors_of(resp) == [(1, None, "Expected 2 values, found 3")]
        assert resp.json()["created"] == 1 and await count(db, Department) == 1

    async def test_not_utf8(self, client, world) -> None:
        resp = await client.post(
            f"{BASE}/departments/csv",
            headers=world.admin,
            files={"file": ("x.csv", "code,name\nCSE,Café\n".encode("utf-16"), "text/csv")},
        )
        assert errors_of(resp) == [(0, None, "File must be UTF-8 encoded CSV")]

    async def test_too_many_rows(self, client, world) -> None:  # settings: max 50 rows
        text = "code,name\n" + "".join(f"D{i},Dept {i}\n" for i in range(51))
        assert errors_of(await upload(client, world.admin, "departments", text)) == [
            (0, None, "Too many rows (max 50)")
        ]

    async def test_json_unknown_key(self, client, world) -> None:
        resp = await client.post(
            f"{BASE}/departments",
            headers=world.admin,
            json={"rows": [{"code": "CSE", "name": "CS", "hod": "x"}]},
        )
        assert errors_of(resp) == [(1, "hod", "Unknown column")]


class TestPartialImport:
    async def test_bad_rows_reported_good_rows_inserted(self, client, world, db) -> None:
        await world.department("CSE")
        text = (
            "code,name,department_code,credits\n"
            "CS101,Intro,CSE,4\n"  # fine
            "CS102,,CSE,4\n"  # missing name
            "CS103,Algo,XYZ,4\n"  # unknown department
            "CS101,Dup,CSE,99\n"  # duplicate + credits out of range
            "CS104,Networks,,\n"  # fine
        )
        resp = await upload(client, world.admin, "courses", text)
        assert errors_of(resp) == [
            (2, "name", "Field required"),
            (3, "department_code", "Unknown department"),
            (4, "credits", "Input should be less than or equal to 40"),
        ]
        body = resp.json()
        assert (body["created"], body["skipped"], body["failed"]) == (2, 0, 3)
        assert set((await db.scalars(select(Course.code))).all()) == {"CS101", "CS104"}

    async def test_existing_rows_are_skipped_not_overwritten(self, client, world, db) -> None:
        await world.department("CSE")
        text = "code,name\nCSE,Renamed\nEE,Electrical\n"
        body = (await upload(client, world.admin, "departments", text)).json()
        assert (body["created"], body["skipped"]) == (1, 1)
        assert body["skipped_rows"] == [{"row": 1, "reason": "Department CSE already exists"}]
        names = dict((await db.execute(select(Department.code, Department.name))).all())
        assert names == {"CSE": "Dept CSE", "EE": "Electrical"}
        again = (await upload(client, world.admin, "departments", text)).json()
        assert (again["created"], again["skipped"]) == (0, 2)

    async def test_dry_run_previews_without_writing(self, client, world, db) -> None:
        await world.department("CSE")
        text = "code,name\nCSE,Renamed\nEE,Electrical\nME,\n"
        resp = await upload(client, world.admin, "departments", text, dry_run=True)
        body = resp.json()
        assert body["dry_run"] is True
        assert (body["created"], body["skipped"], body["failed"]) == (2 - 1, 1, 1)
        assert await count(db, Department) == 1

    async def test_database_unique_key_wins_races(self, client, world, db, app) -> None:
        # Simulate another upload inserting the same code between the check and the insert.
        from app.services.imports import kinds

        original = kinds.DepartmentsImporter.check

        async def racing_check(self, rows, errors, out):  # type: ignore[no-untyped-def]
            plan = await original(self, rows, errors, out)
            self.db.add(Department(code="EE", name="Inserted elsewhere"))
            await self.db.flush()
            return plan

        kinds.DepartmentsImporter.check = racing_check  # type: ignore[method-assign]
        try:
            body = (
                await upload(client, world.admin, "departments", "code,name\nEE,E\nME,M\n")
            ).json()
        finally:
            kinds.DepartmentsImporter.check = original  # type: ignore[method-assign]
        assert (body["created"], body["skipped"]) == (1, 1)
        assert body["skipped_rows"] == [{"row": 1, "reason": "Already exists"}]

    async def test_audit_summary(self, client, world, db) -> None:
        await upload(client, world.admin, "departments", "code,name\nCSE,CS\nX,\n")
        event = await db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "BULK_IMPORT_COMMITTED")
        )
        assert event.meta == {
            "source": "CSV",
            "rows": 2,
            "created": 1,
            "skipped": 0,
            "failed": 1,
        }


class TestSemesterAndOfferingImports:
    async def test_semesters_one_current(self, client, world) -> None:
        text = (
            "code,name,start_date,end_date,is_current\n"
            "2026-M,Monsoon,2026-07-20,2026-11-30,true\n"
            "2027-S,Spring,2027-01-05,2026-12-01,no\n"
            "2027-A,Autumn,2027-07-05,2027-12-01,yes\n"
        )
        resp = await upload(client, world.admin, "semesters", text)
        assert errors_of(resp) == [
            (2, None, "end_date must be after start_date"),
            (3, "is_current", "Only one semester can be current (row 1)"),
        ]
        old = await world.semester("OLD", current=True)
        assert old["is_current"] is True
        text = "code,name,start_date,end_date,is_current\nNEW,New,2027-01-01,2027-05-01,true\n"
        assert (await upload(client, world.admin, "semesters", text)).json()["created"] == 1
        rows = (await client.get("/api/v1/academic/semesters", headers=world.admin)).json()
        assert {r["code"] for r in rows["items"] if r["is_current"]} == {"NEW"}

    async def test_offerings_map_professors(self, client, world) -> None:
        p1, _ = world.user(Role.PROFESSOR, email="p1@iitbhilai.ac.in")
        p2, _ = world.user(Role.PROFESSOR, email="p2@iitbhilai.ac.in")
        world.user(Role.STUDENT, email="s@iitbhilai.ac.in")
        await world.course("CS301")
        await world.semester("2026-M")
        bad = (
            "course_code,semester_code,professor_emails,primary_professor_email\n"
            "CS301,2026-M,p1@iitbhilai.ac.in;s@iitbhilai.ac.in,\n"
            "CS999,2026-X,p1@iitbhilai.ac.in,\n"
        )
        assert errors_of(await upload(client, world.admin, "offerings", bad)) == [
            (1, "professor_emails", "This account is a student, not a professor"),
            (2, "course_code", "Unknown course"),
            (2, "semester_code", "Unknown semester"),
        ]
        good = (
            "course_code,semester_code,professor_emails,primary_professor_email\n"
            "cs301,2026-m,P1@iitbhilai.ac.in; p2@iitbhilai.ac.in,p2@iitbhilai.ac.in\n"
        )
        assert (await upload(client, world.admin, "offerings", good)).json()["created"] == 1
        page = (await client.get("/api/v1/academic/offerings", headers=world.admin)).json()
        profs = page["items"][0]["professors"]
        assert [(p["id"], p["is_primary"]) for p in profs] == [(str(p2), True), (str(p1), False)]
        # Re-importing an existing offering is skipped; the mapping is left untouched.
        single = "course_code,semester_code,professor_emails\nCS301,2026-M,p1@iitbhilai.ac.in\n"
        body = (await upload(client, world.admin, "offerings", single)).json()
        assert (body["created"], body["skipped"]) == (0, 1)


class TestRelationChecks:
    """Every referenced record is checked first so each row gets an exact reason."""

    async def test_professor_reasons(self, client, world) -> None:
        world.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL, email="pending@iitbhilai.ac.in")
        world.user(Role.PROFESSOR, UserStatus.SUSPENDED, email="gone@iitbhilai.ac.in")
        await world.course("CS301")
        await world.semester("2026-M")
        text = (
            "course_code,semester_code,professor_emails\n"
            "CS301,2026-M,nobody@iitbhilai.ac.in\n"
            "CS301,2026-N,pending@iitbhilai.ac.in;gone@iitbhilai.ac.in\n"
        )
        assert errors_of(await upload(client, world.admin, "offerings", text)) == [
            (1, "professor_emails", "No account with this email — upload the professor first"),
            (2, "professor_emails", "The professor's account is pending approval"),
            (2, "professor_emails", "The professor's account is suspended"),
            (2, "semester_code", "Unknown semester"),
        ]

    async def test_inactive_offering_and_unknown_student(self, client, world) -> None:
        off = await world.offering(code="CS301", sem_code="2026-M")
        await client.patch(
            f"/api/v1/academic/offerings/{off['id']}",
            headers=world.admin,
            json={"is_active": False},
        )
        world.user(Role.STUDENT, email="s@iitbhilai.ac.in")
        text = (
            "semester_code,course_code,student_email\n"
            "2026-M,CS301,s@iitbhilai.ac.in\n"
            "2026-M,CS301,ghost@iitbhilai.ac.in\n"
        )
        assert errors_of(await upload(client, world.admin, "enrollments", text)) == [
            (1, "course_code", "This course offering is inactive"),
            (2, "course_code", "This course offering is inactive"),
            (2, "student_email", "No account with this email — upload the student first"),
        ]

    async def test_unknown_department_for_people_and_courses(self, client, world) -> None:
        text = "email,department_code\np@iitbhilai.ac.in,NOPE\n"
        assert errors_of(await upload(client, world.admin, "professors", text)) == [
            (1, "department_code", "Unknown department")
        ]


class TestPeopleImports:
    STUDENTS = (
        "email,roll_no,department_code,program,branch,batch_year\n"
        "a@iitbhilai.ac.in,1234,CSE,btech,CS,2024\n"
        "b@iitbhilai.ac.in,1235,CSE,PHD,AI,2023\n"
    )

    async def test_students_provisioned_and_profiled(self, client, world, db, fake_auth) -> None:
        await world.department("CSE")
        dry = await upload(client, world.admin, "students", self.STUDENTS, dry_run=True)
        assert dry.json()["created"] == 2 and await count(db, AcademicProfile) == 0
        assert fake_auth.provision_calls == [True]

        body = (await upload(client, world.admin, "students", self.STUDENTS)).json()
        assert body["created"] == 2 and body["errors"] == []
        assert fake_auth.provision_calls == [True, True, False]  # dry-run checks, then commit
        profile = await db.scalar(
            select(AcademicProfile).where(AcademicProfile.email == "a@iitbhilai.ac.in")
        )
        assert profile.roll_no == "1234" and profile.program == "BTECH"
        assert profile.role == Role.STUDENT
        assert fake_auth.users[profile.user_id]["role"] == "STUDENT"

    async def test_student_errors(self, client, world, db) -> None:
        await world.department("CSE")
        world.user(Role.PROFESSOR, email="prof@iitbhilai.ac.in")
        text = (
            "email,roll_no,department_code,program,branch,batch_year\n"
            "a@iitbhilai.ac.in,1,CSE,BSC,CS,2024\n"  # bad program
            "prof@iitbhilai.ac.in,2,CSE,BTECH,CS,2024\n"  # auth: role conflict
            "c@gmail.com,3,EE,BTECH,CS,1800\n"  # domain (auth), dept, batch_year
            "d@iitbhilai.ac.in,2,CSE,MSC,CS,2024\n"  # duplicate roll_no
            "not-an-email,5,CSE,MTECH,CS,2024\n"
        )
        errs = errors_of(await upload(client, world.admin, "students", text))
        assert (1, "program", "Input should be 'BTECH', 'MTECH', 'MSC' or 'PHD'") in errs
        assert (2, "email", "Already registered as PROFESSOR") in errs
        assert (3, "batch_year", "Input should be greater than or equal to 1990") in errs
        assert (4, "roll_no", "Duplicate of row 2") in errs
        assert (5, "email", "not a valid email address") in errs
        assert await count(db, AcademicProfile) == 0  # every row had an error

    async def test_existing_students_skipped(self, client, world, db) -> None:
        await world.department("CSE")
        await upload(client, world.admin, "students", self.STUDENTS)
        text = self.STUDENTS + "c@iitbhilai.ac.in,1236,CSE,MSC,Physics,2025\n"
        body = (await upload(client, world.admin, "students", text)).json()
        assert (body["created"], body["skipped"]) == (1, 2)
        assert await count(db, AcademicProfile) == 3

    async def test_roll_no_owned_by_someone_else(self, client, world) -> None:
        await world.department("CSE")
        await upload(client, world.admin, "students", self.STUDENTS)
        text = (
            "email,roll_no,department_code,program,branch,batch_year\n"
            "z@iitbhilai.ac.in,1234,CSE,BTECH,CS,2024\n"
        )
        assert errors_of(await upload(client, world.admin, "students", text)) == [
            (1, "roll_no", "Already assigned to a@iitbhilai.ac.in")
        ]

    async def test_professors(self, client, world, db, fake_auth) -> None:
        await world.department("CSE")
        text = "email,department_code,designation\nx@iitbhilai.ac.in,CSE,\n"
        assert (await upload(client, world.admin, "professors", text)).json()["created"] == 1
        prof = await db.scalar(select(AcademicProfile))
        assert prof.role == Role.PROFESSOR and prof.roll_no is None
        assert fake_auth.users[prof.user_id]["status"] == "ACTIVE"

    async def test_name_column_is_not_accepted(self, client, world, db) -> None:
        # Names come from Google at sign-in; an upload may only identify people by email.
        await world.department("CSE")
        text = "email,name,department_code\nx@iitbhilai.ac.in,Dr X,CSE\n"
        assert errors_of(await upload(client, world.admin, "professors", text)) == [
            (0, "name", "Unknown column; expected: email, department_code, designation")
        ]
        resp = await client.post(
            f"{BASE}/professors",
            headers=world.admin,
            json={"rows": [{"email": "x@iitbhilai.ac.in", "name": "X", "department_code": "CSE"}]},
        )
        assert errors_of(resp) == [(1, "name", "Unknown column")]
        assert await count(db, AcademicProfile) == 0

    async def test_profile_name_comes_from_auth(self, client, world, fake_auth) -> None:
        await world.department("CSE")
        await upload(client, world.admin, "students", self.STUDENTS)
        user = next(u for u in fake_auth.users.values() if u["email"] == "a@iitbhilai.ac.in")
        user["name"] = "Aarav From Google"  # what auth holds after the first sign-in
        page = (
            await client.get("/api/v1/academic/profiles", headers=world.admin, params={"q": "1234"})
        ).json()
        assert [p["name"] for p in page["items"]] == ["Aarav From Google"]


class TestEnrollmentImports:
    async def _setup(self, client, world):  # type: ignore[no-untyped-def]
        await world.department("CSE")
        await upload(client, world.admin, "students", TestPeopleImports.STUDENTS)
        return await world.offering(code="CS301", sem_code="2026-M")

    async def test_by_roll_or_email(self, client, world, db) -> None:
        await self._setup(client, world)
        loose, _ = world.user(Role.STUDENT, email="loose@iitbhilai.ac.in")  # no profile
        text = (
            "semester_code,course_code,student_email,roll_no\n"
            "2026-M,CS301,,1234\n"
            "2026-M,CS301,b@iitbhilai.ac.in,\n"
            "2026-M,CS301,loose@iitbhilai.ac.in,\n"
        )
        body = (await upload(client, world.admin, "enrollments", text)).json()
        assert body["created"] == 3
        again = (await upload(client, world.admin, "enrollments", text)).json()
        assert again["created"] == 0 and again["skipped"] == 3
        assert await count(db, Enrollment) == 3
        row = await db.scalar(select(Enrollment).where(Enrollment.student_id == loose))
        assert row.source == "CSV"

    async def test_errors(self, client, world, db) -> None:
        await self._setup(client, world)
        world.user(Role.PROFESSOR, email="p@iitbhilai.ac.in")
        await world.course("CS999")
        text = (
            "semester_code,course_code,student_email,roll_no\n"
            "2026-M,CS301,,\n"
            "2026-M,CS301,,9999\n"
            "2026-M,CS301,p@iitbhilai.ac.in,\n"
            "2026-M,CS999,a@iitbhilai.ac.in,\n"
            "2026-M,CS301,b@iitbhilai.ac.in,1234\n"
            "2026-M,CS301,,1234\n"
            "2026-M,CS301,a@iitbhilai.ac.in,\n"
        )
        assert errors_of(await upload(client, world.admin, "enrollments", text)) == [
            (1, None, "give student_email or roll_no"),
            (2, "roll_no", "No student with this roll number"),
            (3, "student_email", "This account is a professor, not a student"),
            (4, "course_code", "Course is not offered in this semester"),
            (5, "student_email", "Does not match the roll number"),
            (7, "student_email", "Duplicate of row 6"),
        ]
        assert await count(db, Enrollment) == 1  # row 6 was valid

    async def test_json_api(self, client, world) -> None:
        await self._setup(client, world)
        resp = await client.post(
            f"{BASE}/enrollments",
            headers=world.admin,
            json={"rows": [{"semester_code": "2026-M", "course_code": "CS301", "roll_no": 1235}]},
        )
        assert resp.status_code == 200 and resp.json()["created"] == 1


class TestPermissions:
    @pytest.mark.parametrize("role", [Role.PROFESSOR, Role.STUDENT])
    async def test_admin_only(self, client, world, role) -> None:
        _, headers = world.user(role)
        assert (await client.get(BASE, headers=headers)).status_code == 403
        resp = await upload(client, headers, "departments", "code,name\nX1,X\n")
        assert resp.status_code == 403

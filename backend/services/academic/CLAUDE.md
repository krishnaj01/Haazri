# Academic service (schema `academic`)

Semesters, departments, the course catalog, course offerings (course × semester), professor
mapping, enrollments, academic profiles and bulk imports. Identity/roles stay in auth.

## Tables
`departments(code)`, `semesters(code, is_current — partial unique: one current)`, `courses(code,
department_id, credits, is_active)`, `course_offerings(course_id, semester_id — unique pair,
is_active)`, `offering_professors(offering_id, professor_id, is_primary — partial unique: one
primary)`, `enrollments(offering_id, student_id — unique, source MANUAL|API|CSV)`,
`profiles(user_id PK, email unique, role, department_id, roll_no unique, program
(a code from `institution.programs`, checked on write — plain VARCHAR, no DB check), batch_year, designation)`. The department is the student's branch (no
separate branch field). No name column: names (and avatars) come
from Google via auth and are looked up on read (`ProfileService.to_out`, rosters).

## Permissions (see `tests/api/test_rbac_matrix.py`)
- Read structure/catalog/offerings: `course:read` (everyone). Offerings are role-scoped:
  admin = all, professor = taught by them, student = enrolled in (else 404).
- Rosters `GET /offerings/{id}/enrollments`: `enrollment:read` (professors: own offerings).
- Writes: `course:manage`, `enrollment:manage`, `profile:read`/`profile:manage`,
  `academic:import` — admins only. `/academic/me` = own profile + offerings.

## Imports (`app/services/imports/`)
Kinds: departments, semesters, courses, offerings, professors, students, enrollments. `GET
/academic/imports` lists columns; `/{kind}/template` gives a CSV with an example row.
`POST /{kind}` (JSON rows) and `POST /{kind}/csv` (multipart), both with `?dry_run=`.
Pipeline: header check (file-level errors → 422 `import_invalid`) → per-row pydantic → cross-row
+ DB + auth checks → **insert-only** batch with `ON CONFLICT DO NOTHING`. Report: created /
skipped (already existed) / failed + every row error. Students/professors are provisioned in
auth first (`/internal/users/provision`, email + role only; professors ACTIVE without approval).
People imports take **no name column** — the name is the email's local part until the first Google
sign-in replaces it.

## Internal API (for session/attendance)
`GET /internal/offerings/{id}`, `POST /internal/offerings/lookup`, `GET
/internal/offerings/{id}/roster`, `POST /internal/enrollments/check`, `GET
/internal/students/{id}/offerings`, `POST /internal/students/by-roll` (case-insensitive roll → student id,
students only). Calls session `GET /internal/offerings/{id}/lecture-count`
before deleting an offering.

## Institution rules
`settings.institution` (config file): `programs` codes are the only accepted `program` values (profile
edits → 400 `invalid_program`; imports → row error); `roll_no_pattern` (matched after upper-casing) →
400 `invalid_roll_no` / row error. Import column descriptions/examples use `{domain}`, `{programs}`,
`{program}` placeholders rendered per institution (`Column.render`). `course_offerings.attendance_threshold`
(nullable, 0 < x ≤ 100; NULL = global) is set on create/PATCH (send null to clear), the offerings import
(optional column) and returned in `OfferingOut` and the internal brief.

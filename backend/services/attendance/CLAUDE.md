# Attendance service (schema `attendance`)

Responsibilities: two-phase scan orchestration, attendance records/events, student history and summary,
professor roster + CSV, expiry of unconfirmed records.

## Scan flow (`services/scan_service.py`)
1. `POST /attendance/scan/options {qr_token, scanned_at}` → stamps `received_at`, session `/internal/qr/validate`, short-circuits `already_marked`/`already_confirmed`/`no_temporary_record`/`attendance_expired`, gets assertion options from auth, stores `wa:scan:{student}:{session}:{phase}` (TTL `CHALLENGE_TTL`, overwritten by a newer options call).
2. `POST /attendance/scan/verify {session_id, phase, assertion}` → GETDEL challenge, auth verifies assertion, session re-validates at the stored `scanned_at`, then START: `INSERT … ON CONFLICT DO NOTHING`; FINAL: `SELECT … FOR UPDATE`, TEMPORARY→CONFIRMED. Publishes counts.
Any failure: rollback, audit `SCAN_REJECTED`, re-raise (attendance untouched).

## Tables
`attendance` (UNIQUE(student_id, lecture_session_id); start/final scanned_at + received_at; token hashes),
`attendance_events`.

## Reports
Records carry `offering_id` (academic course offering). `/attendance/me` (+ session briefs from
session-service), `/attendance/me/summary` — every offering the student is enrolled in (academic) or has
attended; percentage = confirmed / lectures_held (CLOSED lectures, session `/internal/offerings/stats`).
`/attendance/sessions/{id}` + `/export.csv` — the offering's professors or an admin (others 404); includes
`absent` = enrolled students with no record (academic roster), also as ABSENT rows in the CSV.

## Dashboard stats (`services/stats_service.py`, routes `routes/stats.py`)
Present = CONFIRMED; incomplete = EXPIRED/TEMPORARY; held = CLOSED lectures (session `/internal/lectures/held`);
rate = present enrolled ÷ (lectures × roster size). Weeks/days cut in `REPORT_TIMEZONE` (Asia/Kolkata);
at risk = below `ATTENDANCE_THRESHOLD` (75) with ≥ 3 lectures held.
- `GET /attendance/me/stats?weeks=` (student): held/present/incomplete per week.
- `GET /attendance/stats/overview?days=` (professor: lectures they're on; admin: all): per-course rates, daily
  lectures, weekly rate, at-risk students, check-in delay histogram.
- `GET /attendance/stats/offerings/{id}` (offering's professors or admin, others 404): per lecture (`rate` counts
  enrolled students only — open-lecture outsiders don't), per student, check-in delays, weekday × hour `slots`.
- `GET /attendance/stats/students/{id}` (professor: courses they teach, admin: all; else 404) and
  `GET /attendance/me/offerings/{id}` (own, enrolled only): per course every held lecture with the outcome,
  class average, streaks and projection. Enrolled courses only.
- Standings carry `current_streak`/`longest_streak` (missed = absent or left early; alert at 3) and `projection`
  (`can_miss` while ≥ threshold, else `need_in_a_row`). Build per-course standings sequentially — one
  AsyncSession can't run queries concurrently (a `gather` here caused 500s).

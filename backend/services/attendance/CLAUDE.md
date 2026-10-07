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
`/attendance/me` (+ session briefs from session-service), `/attendance/me/summary` (percentage =
confirmed / lectures_held, where lectures_held = CLOSED lectures of that course — enrollment is open for now),
`/attendance/sessions/{id}` + `/export.csv` (owner professor or admin; others 404).

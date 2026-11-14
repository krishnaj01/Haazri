# Session service (schema `session`)

Responsibilities: lecture lifecycle, the shared rotating QR, professor WebSocket and the sweeper.
Courses live in the academic service: a lecture belongs to an **offering** (`offering_id`); its course
code/name, semester name and the offering's professor list (`professor_ids`, any of them may run it)
are copied in at creation from academic `/internal/offerings/{id}`.

## Lecture state machine
`CREATED → ACTIVE (started_at) → FINAL_VERIFICATION (ended_at, final_verification_expires_at) → CLOSED (closed_at)`.
Check-in is timed: start sets `check_in_closes_at = started_at + CHECK_IN_WINDOW` (600 s); after it the START QR
is neither generated nor pushed (`GET /qr` → 409 `check_in_closed`, socket sends `{"type":"qr_hidden"}`) and
START scans with `scanned_at ≥ check_in_closes_at` are rejected (`check_in_closed`). `POST /sessions/{id}/reopen-check-in`
(ACTIVE only, else `check_in_not_reopenable`) sets it to now + window, audits `CHECK_IN_REOPENED`, publishes status.
`POST /sessions/{id}/stop-check-in` (ACTIVE only, else `check_in_not_open`) closes it now (idempotent once closed),
audits `CHECK_IN_STOPPED`, publishes status → the socket sends `qr_hidden` and stops generating codes.
`TRANSITIONS` in `services/session_service.py`; each transition locks the row, audits, commits, then
publishes `{"type":"status"}` on Redis channel `session:{id}`. One non-CLOSED lecture per offering.
`open_to_all` (per lecture, default false): when false only students enrolled in the offering may scan.

## QR (`services/qr.py`)
Pure function of `(session secret, session id, phase, time bucket)`: `b64(json{sid,ph,b,iat,exp}).b64(HMAC)`.
No rotation job, identical across replicas. Per-lecture secrets are Fernet-encrypted (`QR_ENCRYPTION_KEY`).

## Scan validation (`POST /internal/qr/validate`, used by attendance)
Rules evaluated at the client's `scanned_at` (ms) with server `received_at`:
1. anti-forgery: `scanned_at ≤ received_at + CLOCK_SKEW`, `received_at − scanned_at ≤ MAX_SCAN_LAG`
2. QR window: `iat ≤ scanned_at ≤ exp + QR_GRACE`
3. lecture window: START `[started_at, ended_at)` and `< check_in_closes_at`, FINAL `[ended_at, closed_at)` (open-ended while null)
4. `attendance_finalized_at` set → `session_finalized`
5. enrollment (unless `open_to_all`): academic `/internal/enrollments/check` → `not_enrolled` (403)
Error codes: `check_in_closed`, `scan_time_in_future`, `scan_too_old`, `qr_malformed`, `qr_invalid_signature`, `qr_expired_at_scan`, `scan_outside_session_window`, `session_finalized`, `session_not_found`, `not_enrolled`.

`GET /sessions/live` is role-scoped: students see enrolled-or-open lectures, professors their own, admins all.
Internal for academic/attendance: `GET /internal/offerings/{id}/lecture-count`, `POST /internal/offerings/stats`,
`POST /internal/lectures/held {offering_ids?, professor_id?, since?}` (CLOSED lectures, oldest first — dashboard stats).

## Realtime
`POST /sessions/{id}/ws-ticket` → single-use ticket; `WS /api/v1/ws/sessions/{id}?ticket=` streams
`status`, `counts` (from attendance, relayed via Redis) and a `qr` message every bucket while the QR is
visible (`qr_hidden` once when check-in closes; a reopen status brings the QR back immediately).

## Sweeper (`services/sweeper.py`)
Redis-locked (one replica). Closes elapsed final windows (`closed_at = final_verification_expires_at`), then
after `EXPIRY_GRACE` (≥ `MAX_SCAN_LAG` + challenge TTL) calls attendance `/internal/sessions/{id}/expire`
until it succeeds, then sets `attendance_finalized_at`.

# Haazri — College Attendance System (configurable per institution; reference deployment IIT Bhilai)

Website-only, two-phase attendance: a professor shows a rotating QR; students scan it and pass
WebAuthn (biometric/PIN) on their single registered device at lecture START → `TEMPORARY`, and
again at the FINAL window → `CONFIRMED`. The check-in QR is timed (10 min by default, stop/reopen
by the professor); professors can also mark a student present by roll number (`MANUAL`, audited). Design source: `distributed_attendance_system_plan_v2.pdf`;
approved implementation plan: `~/.claude/plans/go-through-the-attached-jaunty-engelbart.md`.

## Layout
- `backend/` — uv workspace: `shared/common` (library), `gateway/`, `services/{auth,session,attendance}/`. See [backend/CLAUDE.md](backend/CLAUDE.md).
- `frontend/` — Vite + React + TS + Tailwind v4 + DaisyUI 5 + Zustand + Axios (built on the user's DaisyUI template), served at https://localhost and the ngrok domain. See [frontend/CLAUDE.md](frontend/CLAUDE.md).

## Architecture
```
browser ──HTTPS──▶ nginx ──▶ gateway (JWT, rate limit, routes.yaml, WS relay)
                                 ├─▶ auth        (Google OIDC, users/RBAC, WebAuthn, devices, audit read)
                                 ├─▶ session     (courses, lecture lifecycle, shared QR, WebSocket, sweeper)
                                 ├─▶ attendance  (scan options/verify, records, reports)
                                 └─▶ academic    (semesters, catalog, offerings, enrollments, profiles, imports)
      services ⇄ each other only via /internal/* (X-Internal-Token); one Postgres, schema per service
      (+ append-only `audit` schema); Redis = ephemeral only (challenges, tickets, rate limits, pub/sub)
```

## Invariants (do not break)
- Login only for verified Google accounts of the configured `institution.email_domains` (`hd` claim + email domain, server-side).
- First login picks STUDENT (active) or PROFESSOR (`PENDING_APPROVAL` until an admin approves). Admins come from `BOOTSTRAP_ADMIN_EMAILS`.
- One ACTIVE WebAuthn credential per student (partial unique index). Credentials are never deleted — they are the device history; `users.devices_used` counts them. Professors **and** admins revoke; a device-change request is reviewed only by the professor/admin the student chose.
- The QR is **shared** by the whole class and never globally consumed. A scan is judged at the client's `scanned_at`: inside the QR's own window, inside the lecture window (`started_at`/`ended_at`/`closed_at`), and within anti-forgery bounds of server `received_at` (`CLOCK_SKEW`, `MAX_SCAN_LAG`).
- "Consumed" = the student's attendance row for that phase exists. Rejected scans never mutate attendance (only audit).
- Attendance changes only through a scan (START/FINAL), expiry, or a professor's manual mark on their own lecture (`source=MANUAL` / `marked_by`, audited); admins cannot mark manually.
- No hard-coded tunables: timings/thresholds/limits come from `backend/config/haazri.yaml` (client values via `GET /api/v1/config`).
- Postgres is authoritative; Redis failures fail closed (503) for challenge operations.
- Every mutation writes `audit.events` in the same transaction.
- No message queue (RabbitMQ was explicitly removed by the user).

## Working agreement (from the user)
- The plan is a rough guide; improvements are welcome, but **any change to design, scope, data model, API contract or dependencies must be proposed and approved (AskUserQuestion) before implementing**. Record approved changes in the Decisions log below.
- Commit regularly after each important chunk. Use path aliases for imports (`@/…` in the frontend; absolute `app.…`/`common.…` in Python).
- Use react-icons (no hand-written SVGs), own UI components (no raw HTML controls in pages), and DaisyUI theme tokens from `frontend/src/index.css` only.

## Running
- Tunables (QR timing, check-in/final windows, thresholds, token TTLs, import limits) **and the institution** (name, email domains, programs, UI terms, roll-number format): `backend/config/haazri.yaml`; after editing, `docker compose up -d auth session attendance academic gateway` (the SPA picks the institution up on next load, no rebuild).
- Backend tests (per package): `cd backend/services/auth && uv run pytest` (needs Docker for testcontainers, or `TEST_DATABASE_URL=postgresql+asyncpg://…`).
- Full stack: `cd backend && uv run python scripts/gen_secrets.py && docker compose up --build` (needs `infra/certs/{cert,key}.pem`, see `backend/infra/certs/README.md`).
- E2E (against any running stack): `cd backend && E2E_BASE_URL=… E2E_DATABASE_URL=<superuser asyncpg url> E2E_JWT_PRIVATE_KEY="$(…)" uv run pytest tests/e2e`. Users are seeded in SQL (Google login can't be automated); tokens are minted with the stack's key; WebAuthn uses `SoftAuthenticator` (stack must use `WEBAUTHN_RP_ID=localhost`, origin `https://localhost:5173`, or set `E2E_RP_ID`/`E2E_ORIGIN`). Set `EXPIRY_GRACE_SECONDS=2 SWEEPER_INTERVAL_SECONDS=1` on the session service so the expiry assertion doesn't wait 90s.
- DB panel (dev only): pgAdmin at http://localhost:5050 — no login, "Attendance (dev)" server pre-registered (`infra/pgadmin/servers.json`; password written to a pgpass from `.env` at start-up). Excluded from the prod compose.
- Frontend dev without docker: `cd frontend && VITE_PROXY_TARGET=http://127.0.0.1:<gateway port> npm run dev`.
- Public URL for other devices: `backend/scripts/public_host.sh <ngrok-domain>` then `backend/scripts/tunnel.sh` (nginx :443).

## Progress
- [x] Phase 1 Foundation — common lib, workspace, Postgres schemas/roles, Alembic, gateway
- [x] Phase 2 Auth — Google OIDC, onboarding, approval, refresh rotation, admin users/audit
- [x] Phase 3 WebAuthn & devices — registration, assertion, history/count, change requests, windows
- [x] Phase 4 Session — courses, lifecycle, HMAC bucket QR, WebSocket, sweeper
- [x] Phase 5 Attendance — scan options/verify, scan-time validation, reports, expiry
- [x] Phase 6 Frontend foundation — tokens, UI kit, layouts, store, RTK Query + single-flight refresh, guards
- [x] Phase 7 Frontend features — auth/onboarding, student scan/device/history, professor live QR/lectures, admin approvals/users/courses/audit, shared device requests
- [x] Phase 9 Academic — academic service, enrollment-only scans, imports, admin UI (2026-10-09)
- [x] Post-plan features (2026-11-14) — analytics dashboards, Haazri rename, timed check-in (stop/reopen), manual attendance, shared config file, contrast/scrollbar pass
- [ ] Phase 8 Hardening — e2e passing against docker compose (`-f docker-compose.test.yml`, `E2E_INSECURE_TLS=1` for self-signed certs); still to do: backups, monitoring

## Decisions log
- 2026-10-08 Tailwind **v4** (CSS-first `@theme` tokens) instead of v3. Approved.
- 2026-10-08 **uv workspace** for Python deps (one lockfile). Approved.
- 2026-10-08 RabbitMQ queue proposed then **removed** by the user; scans are processed synchronously.
- 2026-10-08 Professors may review device-change requests and revoke devices alongside admins; device history + count kept. Approved (user request).
- 2026-10-08 Frontend toolchain pinned for compatibility: TypeScript 6.0 (typescript-eslint needs <6.1), ESLint 10 (raw-element ban via core `no-restricted-syntax`, no eslint-plugin-react), React Router 7.
- 2026-10-08 Second frontend `frontend-daisyui/` from the user's DaisyUI template: Zustand + Axios (template stack), template base + attendance features (demo pages dropped), separate docker service on :8443. Approved. Supporting backend change: `GET /auth/google/login?origin=` returns to an allow-listed SPA origin (`FRONTEND_ORIGINS`); WebAuthn origins include :8443.
- 2026-10-08 pgAdmin container added to the dev compose (user request).
- 2026-10-09 Device-change requests are addressed to **one reviewer** the student picks (active professor or admin). Only that reviewer sees and decides it (admins included); admins keep oversight via audit events carrying `reviewer_id`. Approved (user request).
- 2026-10-09 Lecture **room removed** everywhere (DB column dropped, API, both UIs). Approved (user request).
- 2026-10-09 **Academic service** (new, schema `academic`): semesters, departments, course catalog, offerings (course × semester, several professors, one primary), enrollments, academic profiles (roll no, department, program BTECH/MTECH/MSC/PHD, branch, batch year). Bulk API + server-parsed CSV imports with strict templates. Uploaded users are pre-provisioned by email with role preset; uploaded professors are ACTIVE without approval. Approved.
- 2026-10-09 Imports are **partial and insert-only** (user changed this from all-or-nothing): invalid rows are reported (row, column, value, message) and skipped; valid rows go in as one `INSERT … ON CONFLICT DO NOTHING` batch, so rows whose unique key already exists are skipped, never overwritten. A file that cannot be read at all (header/encoding/size) is rejected with 422.
- 2026-10-09 Attendance is **enrolled-only** by default; the professor can mark an individual lecture **open to all** when starting it. Approved.
- 2026-10-09 Existing course/lecture/attendance dev data wiped for the new model (users/devices kept). Approved.
- 2026-10-09 Original RTK frontend **deleted**; the DaisyUI client was renamed to `frontend/` and is served on :443 (the :8443 server is gone). Import-error reports export to CSV and PDF via `jspdf` + `jspdf-autotable`. Approved.
- 2026-10-09 Permission audit (user request): professors no longer hold `user:read` (they could list every account; the plan never granted it and no professor screen used it). Full role × route matrices are tested per service.
- 2026-10-09 Admin uploads carry **only the email** for people (user request): name/avatar always come from Google OAuth. People imports have no `name` column, `/internal/users/provision` takes email + role, `academic.profiles.name` was dropped (names read from auth).
- 2026-11-14 UI clean-up (user request): right settings sidebar removed (theme gallery, fonts, typography sliders, fullscreen); only the IIT Bhilai light/dark themes remain, toggled from the top bar; profile + sign-out moved to an account menu; footer removed; table gear menus replaced by inline edit/delete buttons with tooltips.
- 2026-11-14 Role dashboards with charts (user request): **ECharts** added (user's choice) and read-only stats endpoints — attendance `GET /attendance/me/stats`, `/attendance/stats/overview`, `/attendance/stats/offerings/{id}`; session internal `POST /internal/lectures/held`; auth `GET /admin/audit/summary`. No schema changes. Approved.
- 2026-11-14 Per-course / per-lecture / per-student analytics (user request, approved): attendance `GET /attendance/stats/students/{id}`, `GET /attendance/me/offerings/{id}`; standings gain streaks + 75% projection, course/overview stats gain a weekday × hour heatmap and a left-early count. New pages: student report (`/professor|admin/students/:id`), student course view (`/student/courses/:id`); course and lecture pages gain analytics. No schema changes.
- 2026-11-14 App renamed **Haazri** (user request): `env.appName`/`shortName`, page titles, favicon kept, WebAuthn RP name `Haazri · IIT Bhilai`, gateway docs title. Logo = scanner corners with a tick (single colour); name drawn as "हाZ़री" (Devanagari + a Latin Z aligned to the headline), solid primary, no gradients.
- 2026-11-14 Timed check-in QR (user request, approved): the START QR is shown for `check_in_window_seconds` (600) after "Start lecture", then hidden (no QR generated or pushed; START scans → 409 `check_in_closed`) until the professor reopens check-in (`POST /sessions/{id}/reopen-check-in`, another window). Professors can also stop it early (`POST /sessions/{id}/stop-check-in`, user request; idempotent, audited `CHECK_IN_STOPPED`). New column `session.lecture_sessions.check_in_closes_at`; the live page shows a placeholder instead of the QR while closed.
- 2026-11-14 Shared config file (user request, approved): every tunable lives in `backend/config/haazri.yaml` (`shared` + one section per service; env vars override; unknown keys fail start-up), mounted read-only into the containers (`HAAZRI_CONFIG`). Public `GET /api/v1/config` (gateway) serves the client-facing values (threshold, streak alert, windows); the SPA loads it before rendering.
- 2026-11-14 Manual attendance (user request, approved, **professors only**): `POST /attendance/sessions/{id}/manual {roll_nos}` marks enrolled students (any student if open to all) CONFIRMED by roll number in any lecture state; a checked-in TEMPORARY/EXPIRED row is confirmed in place. New permission `attendance:mark_manual` (professor-only; admins don't hold it). `attendance.attendance` gains `source` (SCAN|MANUAL) and `marked_by`; scan-only columns nullable for MANUAL rows (check constraint keeps them required for SCAN). Academic internal `POST /internal/students/by-roll`. Audited as `ATTENDANCE_MARKED_MANUALLY`. UI: "Add attendance" modal on the lecture page; on the live page an inline roll-number box with a small add button beside the counts (never over the QR), per user request.
- 2026-11-14 Profile dropdown removed (user request): top bar shows a plain name/role/photo badge; Sign out moved to the sidebar footer above "Collapse menu".
- 2026-12-05 **Haazri repo** (`haazri` remote, github.com/krishnaj01/Haazri) diverges from the original college-attendance-system to be usable by any college (user request). Approved scope:
  - One **`institution`** section in `backend/config/haazri.yaml` (name, short_name, email_domains, programs, terms, roll_no_pattern), read by every service as `settings.institution` (`common.institution`) and served to the SPA in `GET /api/v1/config` → `institution`. No frontend rebuild per college.
  - Sign-in: Google only, **several domains** (`hd` and the email domain must both be listed; login hint `hd=*` when there are several). `ALLOWED_DOMAIN` removed. Passkey prompt name defaults to `Haazri · <short_name>`.
  - **Programs** are a configured list (code + label) instead of the fixed BTECH/MTECH/MSC/PHD check; **terminology** (professor, student, roll no, semester, department) renamable in the UI; optional **roll-number regex**; optional **per-offering attendance threshold** falling back to the global one.
  - Branding: institution name only; the Haazri name, wordmark and themes stay.
- 2026-12-05 Dev-only **test logins** (user request, approved): auth setting `test_login_emails` (env `TEST_LOGIN_EMAILS`, kept in the git-ignored `.env`) lists exact addresses that may sign in / be provisioned outside `institution.email_domains` without a Workspace `hd` (Google must still verify the email). The auth service refuses to start with it set when `ENVIRONMENT=prod`.
- Implementation choices (no design change): Google OIDC via PyJWT + httpx (no authlib); one parameterized backend `Dockerfile`; gateway rate limiter fails open if Redis is down (services still fail closed); X-Forwarded-For trusted only from `TRUSTED_PROXIES`; admins hold every permission except student-only ones (marking attendance, owning a device) and professor-only ones (manual attendance).

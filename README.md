# Haazri — QR + passkey attendance for colleges

Haazri is a web app that takes class attendance in two steps. The professor projects a QR code
that changes every few seconds. Students scan it with their phone and confirm with their
fingerprint, face or PIN (a passkey tied to one registered phone). They scan once at the start
of the lecture and once more near the end, so a student who checks in and leaves is recorded
as having left early, not as present.

It runs entirely in the browser: no app to install. Any college that signs in with Google
Workspace can run it by editing one configuration file.

<p align="center">
  <img src="assets/screenshots/professor-live-final.jpg" alt="Professor's live lecture page with the projected QR and the present/checked-in counts" width="100%">
</p>

## Contents
- [Features](#features)
- [Screenshots](#screenshots)
- [How attendance is taken](#how-attendance-is-taken)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Set it up for your college](#set-it-up-for-your-college)
- [Configuration reference](#configuration-reference)
- [Development](#development)
- [Project layout](#project-layout)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Features

**For students**
- Scan the projected QR with the phone camera, with zoom for screens at the back of the room.
- Confirm with a passkey (fingerprint, face or PIN) on the one phone registered to the account.
- Dashboard: attendance % per course, the course's required %, streaks of missed lectures, and how many lectures can still be missed.
- Ask to change phones; the professor or admin the student picks approves the request.

**For professors**
- Start a lecture and project its QR. Check-in stays open for 10 minutes by default; it can be stopped early or reopened.
- Open the final check near the end of the lecture. Students who checked in but miss it are marked *left early*.
- Mark a student present by roll number (recorded as manual and audited).
- Course and lecture analytics: attendance over time, a weekday × hour heatmap, students at risk, and a report for each student.
- Restrict a lecture to enrolled students (the default) or open it to anyone.

**For admins**
- Approve professor accounts. Manage semesters, departments, the course catalogue, course offerings and enrollments.
- Bulk-import people, courses, offerings and enrollments from CSV templates. Invalid rows are listed with the reason; valid rows are still imported.
- Review and revoke devices, browse the audit log, and see institution-wide dashboards.

**Security and integrity**
- Sign-in only with verified Google accounts from your college's domains.
- Each lecture's QR is signed with its own secret and changes every 6 seconds. A scan is checked against the scan time, the QR's window and the lecture's window, so a forwarded screenshot is rejected.
- One active passkey per student; old devices stay in the history and are never deleted.
- Every change is written to an append-only audit log in the same database transaction.

## Screenshots

| Sign-in | Student dashboard (phone) |
|---|---|
| <img src="assets/screenshots/login.jpg" alt="Sign-in page with Google sign-in" width="480"> | <img src="assets/screenshots/student-dashboard-mobile.jpg" alt="Student dashboard on a phone" width="240"> |

| Student dashboard | Check-in closed (professor) |
|---|---|
| <img src="assets/screenshots/student-dashboard.jpg" alt="Student dashboard with attendance per course" width="480"> | <img src="assets/screenshots/professor-live-checkin-closed.jpg" alt="Live lecture page after check-in has closed, with a reopen button" width="480"> |

| Admin imports |
|---|
| <img src="assets/screenshots/admin-imports.jpg" alt="Admin import page with CSV templates and error reports" width="720"> |

Screenshots use demo data.

## How attendance is taken

1. **Start.** The professor starts the lecture and the check-in QR appears on the projector.
2. **Check-in.** A student scans it and confirms with their passkey. Their record is *checked in* (temporary).
3. **Final check.** Near the end, the professor opens the final QR. Scanning it again turns the record into *present* (confirmed).
4. **Close.** When the lecture closes, anyone who checked in but missed the final check becomes *left early*. Anyone with no scan is *absent*.

All students in a room scan the same QR, and a scan is never "used up" for others. A scan is
accepted only if:

- it was taken while that QR was on screen and while the lecture was open;
- it reached the server within `max_scan_lag_seconds` (with `clock_skew_seconds` of tolerance);
- the passkey matches the student's active registered device.

Rejected scans never change attendance. They are only written to the audit log.

## Architecture

```
browser ──HTTPS──▶ nginx ──▶ gateway   (JWT check, rate limits, routing, WebSocket relay)
                               ├─▶ auth        Google sign-in, users & roles, passkeys, devices, audit log
                               ├─▶ session     courses' lectures, QR generation, live WebSocket, sweeper
                               ├─▶ attendance  scan verification, attendance records, reports & analytics
                               └─▶ academic    semesters, catalogue, offerings, enrollments, profiles, imports
```

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, PyJWT, py_webauthn. One uv workspace, one lockfile.
- **Data:** one PostgreSQL database with a schema (and a database role) per service, plus an append-only `audit` schema. Postgres is the source of truth.
- **Redis** holds only short-lived data: passkey challenges, WebSocket tickets, rate limits, pub/sub. If Redis is down, operations that need a challenge fail with 503 instead of skipping the check.
- **Service to service** calls go over HTTP on `/internal/*` with a shared token. There is no message queue; scans are processed synchronously.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, DaisyUI 5, Zustand, Axios, ECharts.

## Quick start

You need Docker with Compose, [uv](https://docs.astral.sh/uv/) and
[mkcert](https://github.com/FiloSottile/mkcert) (or any other way to get a TLS certificate).

```bash
git clone https://github.com/krishnaj01/Haazri.git
cd Haazri/backend

# 1. Secrets: creates backend/.env with random passwords and keys
uv run python scripts/gen_secrets.py --host attendance.local

# 2. TLS: passkeys and the camera only work over HTTPS
cd infra/certs
mkcert -install
mkcert -cert-file cert.pem -key-file key.pem attendance.local localhost 127.0.0.1
cd ../..

# 3. Google sign-in: fill GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and
#    BOOTSTRAP_ADMIN_EMAILS in backend/.env (see below)

# 4. Your college: edit the `institution` section of backend/config/haazri.yaml

# 5. Run
docker compose up --build
```

Open `https://attendance.local` (point that name at your machine in `/etc/hosts` or your
router's DNS). Phones on the same network need the mkcert root CA installed, or use a public
HTTPS URL; see [`backend/infra/certs/README.md`](backend/infra/certs/README.md).

### Google OAuth client

1. In the Google Cloud console, create an **OAuth client ID** of type *Web application*.
2. Add the authorised redirect URI `https://<your-host>/api/v1/auth/google/callback`.
3. Put the client ID and secret into `backend/.env`.

### First admin

Admins are not chosen in the app. Put their addresses in `BOOTSTRAP_ADMIN_EMAILS`
(comma-separated) in `backend/.env`; they become admins on first sign-in. Everyone else picks
*student* or *professor* on first sign-in, and professors wait for an admin's approval. People
imported by an admin get their role straight away.

### Production

`docker-compose.prod.yml` drops the development extras (pgAdmin, the Vite dev server) and
serves the built frontend:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

It sets `ENVIRONMENT=prod` and runs two replicas of each service. Use a real certificate for
your domain and back up the Postgres volume.

## Set it up for your college

Everything that belongs to your college is in the `institution` section of
[`backend/config/haazri.yaml`](backend/config/haazri.yaml). The web app reads it at start-up
from `GET /api/v1/config`, so no frontend rebuild is needed.

```yaml
institution:
  name: Example Institute of Technology
  short_name: EIT
  # A user's email domain and their Google Workspace domain must both be listed.
  email_domains:
    - eit.edu
    - students.eit.edu
  # Programs a student can belong to (code is used in import files, label is shown).
  programs:
    - { code: BTECH, label: B.Tech }
    - { code: MBA, label: MBA }
  # Rename words the app shows. List only what you change.
  terms:
    professor: Faculty
    professors: Faculty
    roll_no: Enrollment no
    roll_nos: Enrollment nos
  # Optional: every roll number must match this regular expression.
  roll_no_pattern: "^[0-9]{8}$"
```

| Key | What it does |
|---|---|
| `name`, `short_name` | Shown on the sign-in page, splash screen and passkey prompt. |
| `email_domains` | Google Workspace domains allowed to sign in. Admin imports accept only these domains. |
| `programs` | Allowed program codes and their labels. |
| `terms` | Renamable words: `professor(s)`, `student(s)`, `roll_no(s)`, `semester(s)`, `department(s)`. |
| `roll_no_pattern` | Regex checked on imports, profile edits and manual attendance. Empty accepts anything. |

After editing, restart the backend services (the browser picks the change up on the next load):

```bash
docker compose up -d auth session attendance academic gateway
```

The required attendance % is global (`attendance.attendance_threshold`, 75 by default). An admin
can override it for a single course offering on that offering's page.

## Configuration reference

Haazri keeps settings in two places:

- **`backend/config/haazri.yaml`**: every tunable, with a comment on each key. This includes QR
  rotation, check-in and final windows, scan tolerances, token lifetimes, the attendance
  threshold, at-risk rules and import limits. Unknown keys stop the service at start-up, so typos
  surface immediately.
- **`backend/.env`**: secrets and deployment values only (never commit it).

Precedence, highest first: environment variables, then `.env`, then `haazri.yaml`, then
built-in defaults.

| `.env` variable | Purpose |
|---|---|
| `PUBLIC_HOST`, `PUBLIC_URL` | Host name and HTTPS URL users open. Also the passkey (WebAuthn) relying party. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database superuser, used only to initialise the database. |
| `AUTH_DB_PASSWORD`, `SESSION_DB_PASSWORD`, `ATTENDANCE_DB_PASSWORD`, `ACADEMIC_DB_PASSWORD` | Passwords for each service's own database role. |
| `INTERNAL_TOKEN` | Shared token for service-to-service calls. |
| `JWT_PRIVATE_KEY` | RS256 key that signs access tokens. |
| `QR_ENCRYPTION_KEY` | Fernet key encrypting each lecture's QR secret. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google OAuth client. |
| `BOOTSTRAP_ADMIN_EMAILS` | Comma-separated addresses that become admins. |
| `TEST_LOGIN_EMAILS` | **Development only.** Exact addresses allowed to sign in outside your domains. Refused when `ENVIRONMENT=prod`. |

`scripts/gen_secrets.py` generates every secret above; you only fill in the Google values and
the admin addresses.

## Development

```bash
# Backend tests (per package; Postgres comes from testcontainers, so Docker must be running)
cd backend/services/auth && uv run pytest        # likewise session, attendance, academic
cd backend/gateway && uv run pytest
cd backend/shared && uv run pytest

# Lint and format
cd backend && uv run ruff format . && uv run ruff check .

# Frontend without Docker, against a running gateway
cd frontend && npm install
VITE_PROXY_TARGET=http://127.0.0.1:<gateway port> npm run dev
npm run lint && npm run type-check
```

End-to-end tests run against a full stack (`docker-compose.test.yml`) with seeded users and a
software passkey authenticator; see `backend/tests/e2e`.

To test on phones outside your network, `backend/scripts/public_host.sh <domain>` and
`backend/scripts/tunnel.sh` expose the local stack through an ngrok domain.

## Project layout

```
backend/
  config/haazri.yaml      all tunables and your institution
  shared/common/          shared library: settings, DB, Redis, RBAC/JWT, errors, audit
  gateway/                edge: auth check, rate limits, routing, WebSocket relay
  services/
    auth/                 Google sign-in, users, passkeys, devices, audit
    session/              lectures, rotating QR, live WebSocket, sweeper
    attendance/           scan verification, records, analytics
    academic/             semesters, catalogue, offerings, enrollments, imports
  infra/                  nginx, Postgres init, Redis, certificates
  scripts/                secrets generator, tunnel helpers
  tests/e2e/              end-to-end tests
frontend/
  src/views/              pages by role (student, professor, admin, shared)
  src/components/         UI kit and attendance components
  src/config/             runtime config and institution helpers
assets/screenshots/       images used in this README
```

## Acknowledgements

The frontend is built on [React DaisyUI Client Template](https://github.com/Slok9931/React_DaisyUI_Client_Template)
by [Slok Tulsyan](https://github.com/Slok9931), which provided its base layout and UI component kit.

## License

[MIT](LICENSE) © 2026 Krishna Jhanwar

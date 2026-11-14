# Backend

uv workspace (Python 3.12, FastAPI, SQLAlchemy 2 async/asyncpg, Alembic, Redis, PyJWT, py_webauthn).
Root `pyproject.toml` holds the workspace, dev deps and ruff/mypy config; `uv.lock` is the single lockfile.

## Packages
| Path | Package | Port | Owns |
|---|---|---|---|
| `shared/common` | `common` | – | settings, db, redis, RBAC/JWT, errors, audit, pagination, rate limit, internal client, app factory, test helpers |
| `gateway/` | `attendance-gateway` | 8000 | nothing stateful — edge auth, rate limits, proxy, WS relay. [CLAUDE.md](gateway/CLAUDE.md) |
| `services/auth` | `auth-service` | 8000 | schema `auth` + `audit`. [CLAUDE.md](services/auth/CLAUDE.md) |
| `services/session` | `session-service` | 8000 | schema `session`. [CLAUDE.md](services/session/CLAUDE.md) |
| `services/attendance` | `attendance-service` | 8000 | schema `attendance`. [CLAUDE.md](services/attendance/CLAUDE.md) |
| `services/academic` | `academic-service` | 8000 | schema `academic`. [CLAUDE.md](services/academic/CLAUDE.md) |

Each service is a top-level `app` package run from its own directory (`[tool.uv] package = false`), so
**never import one service from another** — cross-service data goes through `/internal/*` HTTP only.

## Service layout (identical in every service)
`app/main.py` (`create_app(settings)` → `common.app_factory.create_service_app`), `core/{config,deps}.py`,
`api/v1/routes/*.py` (public, prefixed `/api/v1`), `api/v1/internal/routes.py` (`/internal`, guarded by
`require_internal`), `models/`, `schemas/`, `repositories/` (extend `common.repository.BaseRepository`),
`services/` (business logic + `clients.py` Protocols for other services), `alembic/`, `tests/`.

## Configuration
Tunables live in `config/haazri.yaml` (`shared` + a section per service, keys = setting names).
`common.config.BaseServiceSettings` reads it when `HAAZRI_CONFIG` is set (compose mounts `./config` at
`/config`); precedence: kwargs > env > .env > file > defaults. Unknown keys in a service's own section fail
start-up; `shared` keys apply only where the setting exists. Tests don't set `HAAZRI_CONFIG` (defaults);
each package's `tests/test_config_file.py` checks the repository file loads. New tunable: add the setting,
then the key (with a comment) to the YAML; if the SPA needs it, add it to `gateway/app/public_config.py`.

## Conventions
- RBAC: declare `Alias = permitted(Permission.X)` at module level and type the param `actor: Alias`. Status gating (`require_active`) is built in. Ownership checks live in services and return **404**, never 403, for other people's resources.
- Errors: raise `common.errors.*` (`code` is a stable snake_case string the frontend switches on). Envelope: `{"error": {code, message, details, request_id}}`.
- Every mutation: `write_audit(db, AuditEventType.X, service=…, …)` **before** the commit that persists the change.
- Redis calls that gate security (challenges, tickets) go inside `async with redis_guard():` (→ 503 fail-closed).
- Time: `common.time.utcnow()/now_ms()` only (tests travel time through them).
- Enums are `VARCHAR + CHECK` (`str_enum`), never native PG enums.
- Resources are injected on `app.state` (`db`, `redis`, `jwt_verifier`, `*_client`); lifespan only creates what's missing, so tests pre-populate fakes.

## Migrations
`cd services/<svc> && DATABASE_URL=… uv run alembic revision --autogenerate -m "…"` then review: strip
duplicated `CheckConstraint(name='x')` lines and set `create_constraint=False` on column Enums (the named
`ck_*` constraints are kept). Version table lives in each service's own schema. Auth owns `audit.events`
and its append-only triggers.

## Tests
`uv run pytest` inside a package dir. Postgres via testcontainers (Docker) or `TEST_DATABASE_URL`;
Redis via `fakeredis`; other services via in-process fakes (`tests/conftest.py`) and respx for the HTTP
clients. `common.testing.webauthn.SoftAuthenticator` produces real WebAuthn payloads. Coverage needs
`concurrency = ["greenlet", "thread"]` (already set). Every new endpoint needs: happy path, RBAC (401/403
per role), ownership (404), validation (422) and its state-machine edge cases.

## Lint
`uv run ruff format . && uv run ruff check .` from `backend/`.

# Auth service (schema `auth`, also owns `audit`)

Responsibilities: Google OIDC login, onboarding role choice, professor approval, JWT (RS256) issuing +
JWKS, rotating refresh tokens, WebAuthn registration/assertion, device lifecycle, admin users, audit read.

## Tables
`users` (role nullable until onboarding, `status`, `devices_used`), `refresh_tokens` (hash only, `family_id`
for reuse detection), `webauthn_credentials` (never deleted = device history; partial unique: one ACTIVE per
student), `device_change_requests` (partial unique: one PENDING per student; `reviewer_id` = the professor/admin the student picked), `registration_windows`.

## Flows
- Login: `/auth/google/login` (state/nonce/PKCE in Redis, `hd` hint) → Google → `/auth/google/callback` verifies the ID token, enforces `hd` and the email domain both in `institution.email_domains` (config file; the `hd` hint is the one domain, or `*` for several) and `email_verified`, upserts the user, sets the httpOnly refresh cookie (path `/api/v1/auth`), redirects to `${FRONTEND_URL}/auth/callback?next=…`. The SPA then calls `POST /auth/refresh` for an access token.
- Onboarding: status `ONBOARDING` → `POST /auth/register {role}`; STUDENT→ACTIVE, PROFESSOR→PENDING_APPROVAL.
- Refresh reuse (presenting a rotated token) revokes the whole family and audits `REFRESH_TOKEN_REUSE`.
- `GET /admin/audit/summary?days=` (admin): counts by event type, `SCAN_REJECTED` by `metadata.code`, rejections per local day.
- Device registration allowed when: no ACTIVE credential AND (never registered OR an open, unused window). Approving a change request = revoke ACTIVE + open 24h window + audit, one transaction.
- A change request is addressed to one ACTIVE professor/admin (`GET /devices/reviewers` feeds the student's dropdown). Only that reviewer lists/approves/rejects it — anyone else, admins included, gets 404. `reviewer_id` is in the request/approve/reject audit metadata, so admins see every request in the audit log; `/admin/stats.pending_device_requests` stays system-wide.
- `/internal/webauthn/assertion/{options,verify}` are called by attendance-service; UV is always required; sign-count regression → 403 `clone_suspected` + audit.

## Gotchas
- `JWT_PRIVATE_KEY` must be identical on every replica (dev falls back to an ephemeral key with a warning). `.env` stores it with literal `\n`.
- `SoftAuthenticator` origin/RP must match `WEBAUTHN_ORIGINS`/`WEBAUTHN_RP_ID` in tests.

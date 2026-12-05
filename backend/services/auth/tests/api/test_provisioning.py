import uuid

import pytest
from sqlalchemy import func, select

from app.models import User
from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus
from tests.conftest import identity, login

PROVISION = "/internal/users/provision"
BY_EMAILS = "/internal/users/by-emails"
ACTOR = {"actor_id": str(uuid.uuid4()), "actor_role": "ADMIN"}


def _row(email: str, role: str = "STUDENT") -> dict[str, str]:
    return {"email": email, "role": role}


async def _provision(client, internal, rows, dry_run=False):  # type: ignore[no-untyped-def]
    resp = await client.post(
        PROVISION, headers=internal, json={"users": rows, "dry_run": dry_run, **ACTOR}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


class TestProvision:
    async def test_creates_active_users_with_role(self, client, internal, db) -> None:
        body = await _provision(
            client,
            internal,
            [_row("s1@iitbhilai.ac.in"), _row("P1@IITBHILAI.ac.in", "PROFESSOR")],
        )
        assert body["committed"] is True and body["errors"] == []
        assert [r["outcome"] for r in body["results"]] == ["created", "created"]
        prof = await db.scalar(select(User).where(User.email == "p1@iitbhilai.ac.in"))
        assert prof.role == Role.PROFESSOR and prof.status == UserStatus.ACTIVE
        assert prof.approved_by is not None and prof.google_sub is None
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert events.count("USER_PROVISIONED") == 2

    async def test_dry_run_writes_nothing(self, client, internal, db) -> None:
        body = await _provision(client, internal, [_row("dry@iitbhilai.ac.in")], dry_run=True)
        assert body["committed"] is False and body["results"][0]["id"] is None
        assert await db.scalar(select(func.count()).select_from(User)) == 0

    async def test_one_bad_row_blocks_all(self, client, internal, db) -> None:
        body = await _provision(
            client,
            internal,
            [
                _row("ok@iitbhilai.ac.in"),
                _row("x@gmail.com"),
                _row("ok@iitbhilai.ac.in"),
                _row("y@students.iitbhilai.ac.in"),  # second configured domain: fine
            ],
        )
        assert body["committed"] is False
        assert [(e["index"], e["code"]) for e in body["errors"]] == [
            (1, "email_domain_not_allowed"),
            (2, "duplicate_email"),
        ]
        assert await db.scalar(select(func.count()).select_from(User)) == 0

    @pytest.mark.parametrize(
        ("role", "status", "upload_as", "code"),
        [
            (Role.ADMIN, UserStatus.ACTIVE, "PROFESSOR", "user_is_admin"),
            (Role.STUDENT, UserStatus.ACTIVE, "PROFESSOR", "role_conflict"),
            (Role.STUDENT, UserStatus.SUSPENDED, "STUDENT", "account_blocked"),
            (Role.PROFESSOR, UserStatus.REJECTED, "PROFESSOR", "account_blocked"),
        ],
    )
    async def test_conflicts(self, client, internal, factory, role, status, upload_as, code):  # type: ignore[no-untyped-def]
        user = await factory.user(role, status)
        body = await _provision(client, internal, [_row(user.email, upload_as)])
        assert body["errors"][0]["code"] == code

    async def test_activates_onboarding_and_pending(self, client, internal, factory, db) -> None:
        onboarding = await factory.user(None, UserStatus.ONBOARDING)
        pending = await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        active = await factory.user(Role.STUDENT)
        body = await _provision(
            client,
            internal,
            [_row(onboarding.email), _row(pending.email, "PROFESSOR"), _row(active.email)],
        )
        assert [r["outcome"] for r in body["results"]] == ["activated", "activated", "unchanged"]
        await db.refresh(onboarding)
        await db.refresh(pending)
        assert onboarding.role == Role.STUDENT and onboarding.status == UserStatus.ACTIVE
        assert pending.status == UserStatus.ACTIVE

    async def test_requires_internal_token(self, client) -> None:
        resp = await client.post(PROVISION, json={"users": [], **ACTOR})
        assert resp.status_code == 403

    async def test_uploaded_user_skips_onboarding_on_login(self, client, internal, oidc) -> None:
        await _provision(client, internal, [_row("first@iitbhilai.ac.in", "PROFESSOR")])
        await login(client, oidc, identity("first@iitbhilai.ac.in"))
        resp = await client.post("/api/v1/auth/refresh")
        user = resp.json()["user"]
        assert user["role"] == "PROFESSOR" and user["status"] == "ACTIVE"

    async def test_name_comes_from_google(self, client, internal, oidc, db) -> None:
        await _provision(client, internal, [_row("jane.doe@iitbhilai.ac.in")])
        user = await db.scalar(select(User).where(User.email == "jane.doe@iitbhilai.ac.in"))
        assert user.name == "jane.doe"  # placeholder until the first sign-in
        await login(client, oidc, identity("jane.doe@iitbhilai.ac.in"))
        await db.refresh(user)
        assert user.name != "jane.doe" and user.google_sub is not None

    async def test_uploaded_name_is_ignored(self, client, internal, db) -> None:
        resp = await client.post(
            PROVISION,
            headers=internal,
            json={
                "users": [{"email": "x@iitbhilai.ac.in", "role": "STUDENT", "name": "X"}],
                **ACTOR,
            },
        )
        assert resp.status_code == 200
        user = await db.scalar(select(User).where(User.email == "x@iitbhilai.ac.in"))
        assert user.name == "x"


class TestByEmails:
    async def test_case_insensitive(self, client, internal, factory) -> None:
        user = await factory.user(Role.STUDENT)
        resp = await client.post(
            BY_EMAILS, headers=internal, json={"emails": [user.email.upper(), "nobody@x.y", " "]}
        )
        assert [u["id"] for u in resp.json()] == [str(user.id)]

"""End-to-end tests against a running stack (local processes or docker compose).

Required environment:
  E2E_BASE_URL         gateway URL, e.g. http://127.0.0.1:8100
  E2E_DATABASE_URL     superuser asyncpg URL (only seeds users; Google login can't be automated)
  E2E_JWT_PRIVATE_KEY  the stack's JWT_PRIVATE_KEY (PEM, literal \\n allowed) to mint access tokens
Optional:
  E2E_JWT_KID (auth-key-1), E2E_ORIGIN (https://localhost:5173), E2E_RP_ID (localhost),
  E2E_INSECURE_TLS=1 to accept a self-signed certificate (local nginx)
"""

import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from common.security.jwt import JWTIssuer
from common.security.rbac import Role, UserStatus
from common.testing.webauthn import SoftAuthenticator

BASE_URL = os.getenv("E2E_BASE_URL")
pytestmark = pytest.mark.skipif(not BASE_URL, reason="E2E_BASE_URL not set (no running stack)")

ORIGIN = os.getenv("E2E_ORIGIN", "https://localhost:5173")
RP_ID = os.getenv("E2E_RP_ID", "localhost")
INSECURE_TLS = os.getenv("E2E_INSECURE_TLS") == "1"


@dataclass
class Actor:
    id: uuid.UUID
    email: str
    role: Role
    headers: dict[str, str]
    authenticator: SoftAuthenticator | None = None


@pytest.fixture(scope="session")
def issuer() -> JWTIssuer:
    key = os.environ["E2E_JWT_PRIVATE_KEY"].replace("\\n", "\n")
    return JWTIssuer(
        key,
        kid=os.getenv("E2E_JWT_KID", "auth-key-1"),
        issuer="attendance-auth",
        audience="attendance-api",
        ttl=timedelta(minutes=30),
    )


@pytest.fixture(scope="session")
async def seed(issuer):  # type: ignore[no-untyped-def]
    engine = create_async_engine(os.environ["E2E_DATABASE_URL"])
    created: list[uuid.UUID] = []

    async def make(role: Role) -> Actor:
        uid = uuid.uuid4()
        email = f"e2e-{role.value.lower()}-{uid.hex[:6]}@iitbhilai.ac.in"
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO auth.users (id, email, google_sub, name, role, status,"
                    " devices_used, created_at, updated_at) VALUES"
                    " (:id, :email, :sub, :name, :role, 'ACTIVE', 0, now(), now())"
                ),
                {
                    "id": uid,
                    "email": email,
                    "sub": f"e2e-{uid}",
                    "name": f"E2E {role.value.title()}",
                    "role": role.value,
                },
            )
        created.append(uid)
        token = issuer.issue(user_id=uid, email=email, role=role, status=UserStatus.ACTIVE)
        return Actor(uid, email, role, {"Authorization": f"Bearer {token}"})

    yield make
    async with (
        engine.begin() as conn
    ):  # leave the database as we found it (audit rows stay: append-only)
        await conn.execute(text("DELETE FROM auth.users WHERE id = ANY(:ids)"), {"ids": created})
    await engine.dispose()


@pytest.fixture(scope="session")
async def http() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        base_url=BASE_URL or "", timeout=20, verify=not INSECURE_TLS
    ) as client:
        yield client


async def register_device(http: httpx.AsyncClient, actor: Actor) -> None:
    actor.authenticator = SoftAuthenticator(rp_id=RP_ID, origin=ORIGIN)
    opts = await http.post("/api/v1/webauthn/register/options", headers=actor.headers)
    assert opts.status_code == 200, opts.text
    resp = await http.post(
        "/api/v1/webauthn/register/verify",
        headers=actor.headers,
        json={"credential": actor.authenticator.create(opts.json()), "device_label": "e2e"},
    )
    assert resp.status_code == 201, resp.text

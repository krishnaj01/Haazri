import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import fakeredis
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.core.config import Settings
from app.main import create_app
from app.models import Base
from common.audit import AuditBase
from common.db import Database
from common.security.rbac import Role, UserStatus
from common.testing.db import create_schemas, postgres_url, truncate_all
from common.testing.keys import bearer, make_token, make_verifier

METADATAS = [Base.metadata, AuditBase.metadata]
INTERNAL_TOKEN = "internal-test-token"
DOMAIN = "@iitbhilai.ac.in"


@dataclass
class FakeAuth:
    """In-memory auth directory implementing the same provisioning rules as the auth service."""

    users: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)
    provision_calls: list[bool] = field(default_factory=list)

    def add(
        self,
        role: Role | None = Role.STUDENT,
        status: UserStatus = UserStatus.ACTIVE,
        email: str | None = None,
    ) -> uuid.UUID:
        uid = uuid.uuid4()
        self.users[uid] = {
            "id": str(uid),
            "name": f"User {uid.hex[:4]}",
            "email": (email or f"{uid.hex[:8]}{DOMAIN}").lower(),
            "role": role.value if role else None,
            "status": status.value,
            "avatar_url": None,
        }
        return uid

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        return {i: self.users[i] for i in ids if i in self.users}

    async def by_emails(self, emails: list[str]) -> dict[str, dict[str, Any]]:
        wanted = {e.lower() for e in emails}
        return {u["email"]: u for u in self.users.values() if u["email"] in wanted}

    async def provision(
        self, users: list[dict[str, str]], actor: dict[str, str], *, dry_run: bool
    ) -> dict[str, Any]:
        self.provision_calls.append(dry_run)
        by_email = {u["email"]: u for u in self.users.values()}
        errors, plan = [], []
        for i, row in enumerate(users):
            email = row["email"].lower()
            existing = by_email.get(email)
            if not email.endswith(DOMAIN):
                errors.append({"index": i, "email": email, "code": "d", "message": "bad domain"})
            elif existing and existing["role"] not in (None, row["role"]):
                errors.append(
                    {
                        "index": i,
                        "email": email,
                        "code": "role_conflict",
                        "message": f"Already registered as {existing['role']}",
                    }
                )
            else:
                plan.append((i, email, row, existing))
        if errors or dry_run:
            return {"committed": False, "results": [], "errors": errors}
        results = []
        for i, email, row, existing in plan:
            if existing is None:
                uid = self.add(Role(row["role"]), email=email)
                existing = self.users[uid]
            existing.update(role=row["role"], status="ACTIVE")
            results.append({"index": i, "email": email, "id": existing["id"], "outcome": "created"})
        return {"committed": True, "results": results, "errors": []}


@dataclass
class FakeSessions:
    lectures: dict[uuid.UUID, int] = field(default_factory=dict)

    async def lecture_count(self, offering_id: uuid.UUID) -> int:
        return self.lectures.get(offering_id, 0)


@pytest.fixture(scope="session")
def pg_url() -> AsyncIterator[str]:
    with postgres_url() as url:
        yield url


@pytest.fixture(scope="session")
async def engine(pg_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(pg_url, pool_size=10, max_overflow=10)
    await create_schemas(eng, METADATAS)
    yield eng
    await eng.dispose()


@pytest.fixture(autouse=True)
async def _clean_db(engine: AsyncEngine) -> AsyncIterator[None]:
    yield
    await truncate_all(engine, METADATAS)


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", internal_token=INTERNAL_TOKEN, import_max_rows=50)


@pytest.fixture
def fake_auth() -> FakeAuth:
    return FakeAuth()


@pytest.fixture
def fake_sessions() -> FakeSessions:
    return FakeSessions()


@pytest.fixture
def app(settings, engine, fake_auth, fake_sessions):  # type: ignore[no-untyped-def]
    application = create_app(settings)
    application.state.db = Database.from_engine(engine)
    application.state.redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    application.state.jwt_verifier = make_verifier()
    application.state.auth_client = fake_auth
    application.state.session_client = fake_sessions
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:  # type: ignore[no-untyped-def]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://testserver"
    ) as c:
        yield c


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def internal() -> dict[str, str]:
    return {"X-Internal-Token": INTERNAL_TOKEN}


class World:
    """Users live in the fake auth directory; academic data is created through the API."""

    def __init__(self, client: httpx.AsyncClient, auth: FakeAuth) -> None:
        self.client = client
        self.auth = auth
        self.admin_id, self.admin = self.user(Role.ADMIN)

    def user(
        self, role: Role, status: UserStatus = UserStatus.ACTIVE, email: str | None = None
    ) -> tuple[uuid.UUID, dict[str, str]]:
        uid = self.auth.add(role, status, email)
        return uid, bearer(make_token(user_id=uid, role=role, status=status))

    async def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        resp = await self.client.post(f"/api/v1/academic{path}", headers=self.admin, json=body)
        assert resp.status_code in (200, 201), resp.text
        return resp.json()  # type: ignore[no-any-return]

    async def department(self, code: str = "CSE") -> dict[str, Any]:
        return await self.post("/departments", {"code": code, "name": f"Dept {code}"})

    async def semester(self, code: str = "2026-MONSOON", current: bool = True) -> dict[str, Any]:
        return await self.post(
            "/semesters",
            {
                "code": code,
                "name": code.title(),
                "start_date": "2026-07-20",
                "end_date": "2026-11-30",
                "is_current": current,
            },
        )

    async def course(self, code: str = "CS301", dept_id: str | None = None) -> dict[str, Any]:
        return await self.post(
            "/courses", {"code": code, "name": f"Course {code}", "department_id": dept_id}
        )

    async def offering(
        self, prof_ids: list[uuid.UUID] | None = None, *, code: str = "CS301", sem_code: str = "S1"
    ) -> dict[str, Any]:
        if prof_ids is None:
            prof_ids = [self.user(Role.PROFESSOR)[0]]
        course = await self.course(code)
        sem = await self.semester(sem_code, current=False)
        return await self.post(
            "/offerings",
            {
                "course_id": course["id"],
                "semester_id": sem["id"],
                "professor_ids": [str(p) for p in prof_ids],
            },
        )


@pytest.fixture
def world(client, fake_auth) -> World:  # type: ignore[no-untyped-def]
    return World(client, fake_auth)

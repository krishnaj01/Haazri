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
from app.models import Base, Course
from app.services.qr import SecretBox
from common.audit import AuditBase
from common.db import Database
from common.errors import ServiceUnavailable
from common.internal import UpstreamError
from common.security.rbac import Role, UserStatus
from common.testing.db import create_schemas, postgres_url, truncate_all
from common.testing.keys import bearer, make_token, make_verifier

METADATAS = [Base.metadata, AuditBase.metadata]
INTERNAL_TOKEN = "internal-test-token"
QR_KEY = SecretBox.generate_key()


@dataclass
class FakeAuth:
    users: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)

    def add(self, role: Role = Role.PROFESSOR, status: UserStatus = UserStatus.ACTIVE) -> uuid.UUID:
        uid = uuid.uuid4()
        self.users[uid] = {
            "id": str(uid),
            "name": f"User {uid.hex[:4]}",
            "email": f"{uid.hex[:8]}@iitbhilai.ac.in",
            "role": role.value,
            "status": status.value,
            "avatar_url": None,
        }
        return uid

    async def get_user(self, user_id: uuid.UUID) -> dict[str, Any]:
        if user_id not in self.users:
            raise UpstreamError("not found", code="user_not_found", status_code=404)
        return self.users[user_id]

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        return {i: self.users[i] for i in ids if i in self.users}


@dataclass
class FakeAttendance:
    expired: list[uuid.UUID] = field(default_factory=list)
    fail: bool = False
    count_values: dict[str, int] = field(
        default_factory=lambda: {"temporary": 0, "confirmed": 0, "expired": 0}
    )

    async def expire_session(self, session_id: uuid.UUID) -> dict[str, Any]:
        if self.fail:
            raise ServiceUnavailable(code="upstream_unavailable")
        self.expired.append(session_id)
        return {"expired": 0}

    async def counts(self, session_id: uuid.UUID) -> dict[str, int]:
        if self.fail:
            raise ServiceUnavailable(code="upstream_unavailable")
        return self.count_values


@pytest.fixture(scope="session")
def pg_url() -> AsyncIterator[str]:
    with postgres_url() as url:
        yield url


@pytest.fixture(scope="session")
async def engine(pg_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(pg_url, pool_size=20, max_overflow=20)
    await create_schemas(eng, METADATAS)
    yield eng
    await eng.dispose()


@pytest.fixture(autouse=True)
async def _clean_db(engine: AsyncEngine) -> AsyncIterator[None]:
    yield
    await truncate_all(engine, METADATAS)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment="test",
        internal_token=INTERNAL_TOKEN,
        qr_encryption_key=QR_KEY,
        frontend_url="https://app.test",
    )


@pytest.fixture
def redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def fake_auth() -> FakeAuth:
    return FakeAuth()


@pytest.fixture
def fake_attendance() -> FakeAttendance:
    return FakeAttendance()


def build_app(settings, db: Database, redis, fake_auth, fake_attendance):  # type: ignore[no-untyped-def]
    application = create_app(settings, run_sweeper=False)
    application.state.db = db
    application.state.redis = redis
    application.state.jwt_verifier = make_verifier()
    application.state.auth_client = fake_auth
    application.state.attendance_client = fake_attendance
    return application


@pytest.fixture
def app(settings, engine, redis, fake_auth, fake_attendance):  # type: ignore[no-untyped-def]
    return build_app(settings, Database.from_engine(engine), redis, fake_auth, fake_attendance)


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
    """Builds users (in the fake auth directory) and courses (in the DB)."""

    def __init__(self, db: AsyncSession, auth: FakeAuth) -> None:
        self.db = db
        self.auth = auth

    def user(
        self, role: Role, status: UserStatus = UserStatus.ACTIVE
    ) -> tuple[uuid.UUID, dict[str, str]]:
        uid = self.auth.add(role, status)
        return uid, bearer(make_token(user_id=uid, role=role, status=status))

    def professor(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.PROFESSOR)

    def admin(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.ADMIN)

    def student(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.STUDENT)

    async def course(
        self, professor_id: uuid.UUID, *, code: str | None = None, active: bool = True
    ) -> Course:
        course = Course(
            code=code or f"CS{uuid.uuid4().hex[:5].upper()}",
            name="Distributed Systems",
            semester="2026-ODD",
            professor_id=professor_id,
            is_active=active,
        )
        self.db.add(course)
        await self.db.commit()
        return course


@pytest.fixture
def world(db: AsyncSession, fake_auth: FakeAuth) -> World:
    return World(db, fake_auth)


async def live_session(client: httpx.AsyncClient, world: World, *, end: bool = False):  # type: ignore[no-untyped-def]
    """Create + start (and optionally end) a lecture; returns (session_json, prof_headers)."""
    prof, headers = world.professor()
    course = await world.course(prof)
    s = (
        await client.post(
            "/api/v1/sessions", headers=headers, json={"course_id": str(course.id), "room": "LH-1"}
        )
    ).json()
    s = (await client.post(f"/api/v1/sessions/{s['id']}/start", headers=headers)).json()
    if end:
        s = (await client.post(f"/api/v1/sessions/{s['id']}/end", headers=headers, json={})).json()
    return s, headers

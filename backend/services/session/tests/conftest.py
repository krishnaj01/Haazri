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
class FakeOffering:
    id: uuid.UUID
    code: str
    professor_ids: list[uuid.UUID]
    active: bool = True


@dataclass
class FakeAcademic:
    """Offerings + enrollments. Everyone counts as enrolled unless `strict` is set."""

    offerings: dict[uuid.UUID, FakeOffering] = field(default_factory=dict)
    enrolled: set[tuple[uuid.UUID, uuid.UUID]] = field(default_factory=set)
    strict: bool = False

    def add(self, professor_ids: list[uuid.UUID], code: str, active: bool) -> FakeOffering:
        o = FakeOffering(uuid.uuid4(), code, professor_ids, active)
        self.offerings[o.id] = o
        return o

    async def get_offering(self, offering_id: uuid.UUID) -> dict[str, Any]:
        o = self.offerings.get(offering_id)
        if o is None:
            raise UpstreamError("not found", code="offering_not_found", status_code=404)
        return {
            "id": str(o.id),
            "course_code": o.code,
            "course_name": "Distributed Systems",
            "semester_code": "2026-M",
            "semester_name": "Monsoon 2026",
            "is_active": o.active,
            "professor_ids": [str(p) for p in o.professor_ids],
            "primary_professor_id": str(o.professor_ids[0]) if o.professor_ids else None,
        }

    async def is_enrolled(self, offering_id: uuid.UUID, student_id: uuid.UUID) -> bool:
        return not self.strict or (offering_id, student_id) in self.enrolled

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        if not self.strict:
            return list(self.offerings)
        return [o for o, s in self.enrolled if s == student_id]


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
def fake_academic() -> FakeAcademic:
    return FakeAcademic()


@pytest.fixture
def fake_attendance() -> FakeAttendance:
    return FakeAttendance()


def build_app(settings, db: Database, redis, fake_academic, fake_attendance):  # type: ignore[no-untyped-def]
    application = create_app(settings, run_sweeper=False)
    application.state.db = db
    application.state.redis = redis
    application.state.jwt_verifier = make_verifier()
    application.state.academic_client = fake_academic
    application.state.attendance_client = fake_attendance
    return application


@pytest.fixture
def app(settings, engine, redis, fake_academic, fake_attendance):  # type: ignore[no-untyped-def]
    return build_app(settings, Database.from_engine(engine), redis, fake_academic, fake_attendance)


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
    """Builds users (signed tokens) and course offerings (in the fake academic directory)."""

    def __init__(self, db: AsyncSession, academic: FakeAcademic) -> None:
        self.db = db
        self.academic = academic

    def user(
        self, role: Role, status: UserStatus = UserStatus.ACTIVE
    ) -> tuple[uuid.UUID, dict[str, str]]:
        uid = uuid.uuid4()
        return uid, bearer(make_token(user_id=uid, role=role, status=status))

    def professor(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.PROFESSOR)

    def admin(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.ADMIN)

    def student(self) -> tuple[uuid.UUID, dict[str, str]]:
        return self.user(Role.STUDENT)

    async def course(
        self, professor_id: uuid.UUID, *, code: str | None = None, active: bool = True
    ) -> FakeOffering:
        return self.academic.add(
            [professor_id], code or f"CS{uuid.uuid4().hex[:5].upper()}", active
        )


@pytest.fixture
def world(db: AsyncSession, fake_academic: FakeAcademic) -> World:
    return World(db, fake_academic)


async def live_session(client: httpx.AsyncClient, world: World, *, end: bool = False):  # type: ignore[no-untyped-def]
    """Create + start (and optionally end) a lecture; returns (session_json, prof_headers)."""
    prof, headers = world.professor()
    course = await world.course(prof)
    s = (
        await client.post("/api/v1/sessions", headers=headers, json={"offering_id": str(course.id)})
    ).json()
    s = (await client.post(f"/api/v1/sessions/{s['id']}/start", headers=headers)).json()
    if end:
        s = (await client.post(f"/api/v1/sessions/{s['id']}/end", headers=headers, json={})).json()
    return s, headers

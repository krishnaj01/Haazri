import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime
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
from common.errors import AppError, Conflict
from common.internal import UpstreamError
from common.security.rbac import Role, UserStatus
from common.testing.db import create_schemas, postgres_url, truncate_all
from common.testing.keys import bearer, make_token, make_verifier
from common.time import now_ms, utcnow

METADATAS = [Base.metadata, AuditBase.metadata]
INTERNAL_TOKEN = "internal-test-token"


@dataclass
class FakeSession:
    id: uuid.UUID
    offering_id: uuid.UUID
    professor_id: uuid.UUID
    phase: str = "START"
    status: str = "ACTIVE"
    course_code: str = "CS301"
    course_name: str = "Distributed Systems"
    started_at: datetime = field(default_factory=utcnow)
    open_to_all: bool = False

    @property
    def token(self) -> str:
        return f"qr:{self.id}:{self.phase}:{uuid.uuid4().hex[:6]}"

    def as_dict(self) -> dict[str, Any]:
        now = utcnow().isoformat()
        return {
            "id": str(self.id),
            "offering_id": str(self.offering_id),
            "course_code": self.course_code,
            "course_name": self.course_name,
            "professor_id": str(self.professor_id),
            "professor_ids": [str(self.professor_id)],
            "semester_name": "Monsoon 2026",
            "open_to_all": self.open_to_all,
            "status": self.status,
            "created_at": now,
            "started_at": self.started_at.isoformat(),
            "ended_at": None,
            "final_verification_expires_at": None,
            "closed_at": None,
        }


@dataclass
class FakeSessions:
    """Mimics session-service: tokens look like 'qr:<session_id>:<phase>:<nonce>'."""

    sessions: dict[uuid.UUID, FakeSession] = field(default_factory=dict)
    fail_with: AppError | None = None
    fail_on_call: int | None = None  # fail only the N-th validate call (1-based)
    calls: list[dict[str, Any]] = field(default_factory=list)
    held: dict[uuid.UUID, int] = field(default_factory=dict)

    def add(
        self, professor_id: uuid.UUID | None = None, offering_id: uuid.UUID | None = None
    ) -> FakeSession:
        s = FakeSession(
            id=uuid.uuid4(),
            offering_id=offering_id or uuid.uuid4(),
            professor_id=professor_id or uuid.uuid4(),
        )
        self.sessions[s.id] = s
        return s

    async def validate(
        self, *, token: str, student_id: uuid.UUID, scanned_at: int, received_at: int
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "token": token,
                "student_id": student_id,
                "scanned_at": scanned_at,
                "received_at": received_at,
            }
        )
        if self.fail_with and (self.fail_on_call is None or self.fail_on_call == len(self.calls)):
            raise self.fail_with
        try:
            _, sid, phase, _ = token.split(":")
            s = self.sessions[uuid.UUID(sid)]
        except (ValueError, KeyError):
            raise UpstreamError("bad", code="qr_malformed", status_code=400) from None
        return {
            "session_id": str(s.id),
            "offering_id": str(s.offering_id),
            "professor_id": str(s.professor_id),
            "phase": phase,
            "qr_fingerprint": "f" * 64,
        }

    async def get(self, session_id: uuid.UUID) -> dict[str, Any]:
        if session_id not in self.sessions:
            raise UpstreamError("nf", code="session_not_found", status_code=404)
        return self.sessions[session_id].as_dict()

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        return {i: self.sessions[i].as_dict() for i in ids if i in self.sessions}

    async def lectures_held(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        return {o: self.held.get(o, 0) for o in offering_ids}

    async def held_lectures(
        self,
        *,
        offering_ids: list[uuid.UUID] | None = None,
        professor_id: uuid.UUID | None = None,
        since: datetime | None = None,
    ) -> list[dict[str, Any]]:
        return [
            s.as_dict()
            for s in sorted(self.sessions.values(), key=lambda s: s.started_at)
            if s.status == "CLOSED"
            and (offering_ids is None or s.offering_id in offering_ids)
            and (professor_id is None or s.professor_id == professor_id)
            and (since is None or s.started_at >= since)
        ]


@dataclass
class FakeAcademic:
    enrolled: dict[uuid.UUID, set[uuid.UUID]] = field(default_factory=dict)  # offering -> students
    professors: dict[uuid.UUID, list[uuid.UUID]] = field(default_factory=dict)
    unknown: set[uuid.UUID] = field(default_factory=set)  # offerings that "don't exist"
    rolls: dict[str, uuid.UUID] = field(default_factory=dict)  # upper-case roll -> student
    thresholds: dict[uuid.UUID, float] = field(default_factory=dict)  # offering's own required %

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        return {
            o: {
                "id": str(o),
                "course_code": f"C-{str(o)[:4]}",
                "course_name": "Course",
                "semester_name": "2026-ODD",
                "professor_ids": [str(p) for p in self.professors.get(o, [])],
                "attendance_threshold": self.thresholds.get(o),
            }
            for o in ids
            if o not in self.unknown
        }

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        return [o for o, students in self.enrolled.items() if student_id in students]

    async def roster(self, offering_id: uuid.UUID) -> list[uuid.UUID]:
        return sorted(self.enrolled.get(offering_id, set()))

    async def students_by_roll(self, roll_nos: list[str]) -> dict[str, uuid.UUID]:
        return {r: self.rolls[r] for r in roll_nos if r in self.rolls}


@dataclass
class FakeAuth:
    """Mimics auth-service WebAuthn: an assertion is valid iff it echoes the challenge."""

    credential_ids: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)
    fail_with: AppError | None = None
    names: dict[uuid.UUID, dict[str, Any]] = field(default_factory=dict)

    async def assertion_options(self, student_id: uuid.UUID) -> dict[str, Any]:
        if self.fail_with:
            raise self.fail_with
        challenge = uuid.uuid4().hex
        return {
            "options": {"challenge": challenge, "userVerification": "required"},
            "challenge": challenge,
        }

    async def assertion_verify(
        self, student_id: uuid.UUID, credential: dict[str, Any], expected_challenge: str
    ) -> dict[str, Any]:
        if self.fail_with:
            raise self.fail_with
        if credential.get("challenge") != expected_challenge:
            raise UpstreamError("bad sig", code="webauthn_invalid", status_code=403)
        cred = self.credential_ids.setdefault(student_id, uuid.uuid4())
        return {"credential_id": str(cred), "sign_count": 1}

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        return {
            i: self.names.get(
                i,
                {
                    "id": str(i),
                    "name": f"Student {str(i)[:4]}",
                    "email": f"{str(i)[:8]}@iitbhilai.ac.in",
                },
            )
            for i in ids
        }


@pytest.fixture(scope="session")
def pg_url() -> AsyncIterator[str]:
    with postgres_url() as url:
        yield url


@pytest.fixture(scope="session")
async def engine(pg_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(pg_url, pool_size=30, max_overflow=20)
    await create_schemas(eng, METADATAS)
    yield eng
    await eng.dispose()


@pytest.fixture(autouse=True)
async def _clean_db(engine: AsyncEngine) -> AsyncIterator[None]:
    yield
    await truncate_all(engine, METADATAS)


@pytest.fixture
def settings() -> Settings:
    return Settings(environment="test", internal_token=INTERNAL_TOKEN)


@pytest.fixture
def redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def sessions() -> FakeSessions:
    return FakeSessions()


@pytest.fixture
def auth() -> FakeAuth:
    return FakeAuth()


@pytest.fixture
def academic() -> FakeAcademic:
    return FakeAcademic()


@pytest.fixture
def app(settings, engine, redis, sessions, auth, academic):  # type: ignore[no-untyped-def]
    application = create_app(settings)
    application.state.db = Database.from_engine(engine)
    application.state.redis = redis
    application.state.jwt_verifier = make_verifier()
    application.state.auth_client = auth
    application.state.session_client = sessions
    application.state.academic_client = academic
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


def user(
    role: Role = Role.STUDENT, status: UserStatus = UserStatus.ACTIVE
) -> tuple[uuid.UUID, dict[str, str]]:
    uid = uuid.uuid4()
    return uid, bearer(make_token(user_id=uid, role=role, status=status))


async def scan(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    session: FakeSession,
    *,
    scanned_at: int | None = None,
    assertion: dict[str, Any] | None = None,
) -> httpx.Response:
    """Full two-step scan. Returns the /verify response (or /options if it short-circuits)."""
    opts = await client.post(
        "/api/v1/attendance/scan/options",
        headers=headers,
        json={"qr_token": session.token, "scanned_at": scanned_at or now_ms()},
    )
    if opts.status_code != 200 or opts.json()["outcome"] != "challenge":
        return opts
    body = opts.json()
    return await client.post(
        "/api/v1/attendance/scan/verify",
        headers=headers,
        json={
            "session_id": body["session_id"],
            "phase": body["phase"],
            "assertion": assertion
            if assertion is not None
            else {"challenge": body["options"]["challenge"]},
            "device_info": {"ua": "pytest"},
        },
    )


__all__ = ["Conflict", "datetime", "scan", "user"]

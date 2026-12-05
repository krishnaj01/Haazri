import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

import fakeredis
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.core.config import Settings
from app.main import create_app
from app.models import Base, User
from app.services.google_oidc import OIDCIdentity
from common.audit import AuditBase
from common.db import Database
from common.errors import BadRequest
from common.institution import Institution
from common.security.rbac import Role, UserStatus
from common.testing.db import create_schemas, postgres_url, truncate_all
from common.testing.keys import test_private_key_pem
from common.testing.webauthn import SoftAuthenticator

METADATAS = [Base.metadata, AuditBase.metadata]
INTERNAL_TOKEN = "internal-test-token"
FRONTEND = "https://app.test"
ORIGIN = "https://localhost:5173"


@dataclass
class FakeOIDC:
    """Stands in for Google: `identities[code]` is what the code exchanges to."""

    identities: dict[str, OIDCIdentity] = field(default_factory=dict)
    last_nonce: str | None = None

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        self.last_nonce = nonce
        return f"https://accounts.google.test/auth?state={state}&nonce={nonce}&cc={code_challenge}"

    async def exchange(self, *, code: str, code_verifier: str, nonce: str) -> OIDCIdentity:
        if code not in self.identities:
            raise BadRequest("bad code", code="oidc_exchange_failed")
        return self.identities[code]


def identity(
    email: str, *, hd: str | None = "iitbhilai.ac.in", verified: bool = True
) -> OIDCIdentity:
    return OIDCIdentity(
        sub=f"google-{email}",
        email=email,
        email_verified=verified,
        hosted_domain=hd,
        name=email.split("@")[0].title(),
        picture=None,
    )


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
        jwt_private_key=test_private_key_pem(),
        internal_token=INTERNAL_TOKEN,
        google_client_id="test-client",
        bootstrap_admin_emails=["boss@iitbhilai.ac.in"],
        institution=Institution(email_domains=["iitbhilai.ac.in", "students.iitbhilai.ac.in"]),
        frontend_url=FRONTEND,
        frontend_origins=["https://second.test"],
        webauthn_rp_id="localhost",
        webauthn_origins=[ORIGIN],
    )


@pytest.fixture
def oidc() -> FakeOIDC:
    return FakeOIDC()


@pytest.fixture
def redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def app(
    settings: Settings, engine: AsyncEngine, redis: fakeredis.aioredis.FakeRedis, oidc: FakeOIDC
):  # type: ignore[no-untyped-def]
    application = create_app(settings)
    application.state.db = Database.from_engine(engine)
    application.state.redis = redis
    application.state.oidc = oidc
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:  # type: ignore[no-untyped-def]
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="https://testserver") as c:
        yield c


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def internal() -> dict[str, str]:
    return {"X-Internal-Token": INTERNAL_TOKEN}


class Factory:
    def __init__(self, db: AsyncSession, app) -> None:  # type: ignore[no-untyped-def]
        self.db = db
        self.app = app

    async def user(
        self,
        role: Role | None = Role.STUDENT,
        status: UserStatus = UserStatus.ACTIVE,
        email: str | None = None,
    ) -> User:
        email = email or f"{uuid.uuid4().hex[:10]}@iitbhilai.ac.in"
        user = User(
            email=email, name=email.split("@")[0], role=role, status=status, google_sub=f"g-{email}"
        )
        self.db.add(user)
        await self.db.commit()
        return user

    def headers(self, user: User) -> dict[str, str]:
        token = self.app.state.jwt_issuer.issue(
            user_id=user.id, email=user.email, role=user.role, status=user.status
        )
        return {"Authorization": f"Bearer {token}"}

    async def user_with_headers(
        self, role: Role | None = Role.STUDENT, status: UserStatus = UserStatus.ACTIVE
    ):  # type: ignore[no-untyped-def]
        user = await self.user(role, status)
        return user, self.headers(user)


@pytest.fixture
def factory(db: AsyncSession, app) -> Factory:  # type: ignore[no-untyped-def]
    return Factory(db, app)


async def login(
    client: httpx.AsyncClient,
    oidc: FakeOIDC,
    ident: OIDCIdentity,
    next_path: str = "/",
    origin: str | None = None,
) -> httpx.Response:
    """Drive the full Google redirect dance; returns the callback response."""
    params = {"next": next_path} | ({"origin": origin} if origin else {})
    start = await client.get("/api/v1/auth/google/login", params=params)
    assert start.status_code == 302
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    code = uuid.uuid4().hex
    oidc.identities[code] = ident
    return await client.get("/api/v1/auth/google/callback", params={"code": code, "state": state})


async def register_device(client: httpx.AsyncClient, headers: dict[str, str]) -> SoftAuthenticator:
    auth = SoftAuthenticator(rp_id="localhost", origin=ORIGIN)
    opts = await client.post("/api/v1/webauthn/register/options", headers=headers)
    assert opts.status_code == 200, opts.text
    resp = await client.post(
        "/api/v1/webauthn/register/verify",
        headers=headers,
        json={"credential": auth.create(opts.json()), "device_label": "Pixel"},
    )
    assert resp.status_code == 201, resp.text
    return auth

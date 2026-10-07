"""RS256 JWT issuing (auth-service only) and verification (every service + gateway).

Verification keys come either from a static PEM (tests/dev) or from the auth service's
JWKS endpoint, cached in-process with a TTL and refreshed on unknown `kid`.
"""

import asyncio
import time
import uuid
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from pydantic import BaseModel

from common.errors import ServiceUnavailable, Unauthorized
from common.logging import get_logger
from common.security.rbac import Role, UserStatus
from common.time import utcnow

log = get_logger(__name__)
ALGORITHM = "RS256"


class TokenClaims(BaseModel):
    sub: UUID
    email: str
    role: Role | None = None
    status: UserStatus
    jti: str
    exp: int
    iat: int
    typ: Literal["access"] = "access"


def generate_rsa_private_key_pem() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


def public_pem_from_private(private_pem: str) -> str:
    key = serialization.load_pem_private_key(private_pem.encode(), password=None)
    return (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )


class JWTIssuer:
    """Signs access tokens. Only the auth service holds the private key."""

    def __init__(
        self, private_key_pem: str, *, kid: str, issuer: str, audience: str, ttl: timedelta
    ) -> None:
        self._private_key = serialization.load_pem_private_key(private_key_pem.encode(), None)
        self.kid = kid
        self.issuer = issuer
        self.audience = audience
        self.ttl = ttl

    def issue(self, *, user_id: UUID, email: str, role: Role | None, status: UserStatus) -> str:
        now = utcnow()
        payload: dict[str, Any] = {
            "sub": str(user_id),
            "email": email,
            "role": role.value if role else None,
            "status": status.value,
            "typ": "access",
            "jti": uuid.uuid4().hex,
            "iat": int(now.timestamp()),
            "nbf": int(now.timestamp()),
            "exp": int((now + self.ttl).timestamp()),
            "iss": self.issuer,
            "aud": self.audience,
        }
        return jwt.encode(
            payload, self._private_key, algorithm=ALGORITHM, headers={"kid": self.kid}
        )  # type: ignore[arg-type]

    def public_key_pem(self) -> str:
        return (
            self._private_key.public_key()
            .public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
            )
            .decode()
        )

    def jwks(self) -> dict[str, Any]:
        jwk: dict[str, Any] = RSAAlgorithm.to_jwk(self._private_key.public_key(), as_dict=True)  # type: ignore[arg-type]
        jwk.update({"kid": self.kid, "alg": ALGORITHM, "use": "sig"})
        return {"keys": [jwk]}


class JWTVerifier:
    """Verifies access tokens against a static key or a cached JWKS."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        public_key_pem: str | None = None,
        jwks_url: str | None = None,
        cache_seconds: int = 300,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not public_key_pem and not jwks_url:
            raise ValueError("JWTVerifier needs public_key_pem or jwks_url")
        self.issuer = issuer
        self.audience = audience
        self._static_key = (
            serialization.load_pem_public_key(public_key_pem.encode()) if public_key_pem else None
        )
        self._jwks_url = jwks_url
        self._cache_seconds = cache_seconds
        self._keys: dict[str, Any] = {}
        self._fetched_at = 0.0
        self._lock = asyncio.Lock()
        self._http = http_client

    async def _refresh_jwks(self, force: bool = False) -> None:
        async with self._lock:
            fresh = time.monotonic() - self._fetched_at < self._cache_seconds
            # Even when forced, don't hammer the JWKS endpoint more than every 10s.
            if (fresh and not force) or (force and time.monotonic() - self._fetched_at < 10):
                return
            assert self._jwks_url
            try:
                client = self._http or httpx.AsyncClient(timeout=5)
                try:
                    resp = await client.get(self._jwks_url)
                    resp.raise_for_status()
                    data = resp.json()
                finally:
                    if self._http is None:
                        await client.aclose()
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("jwks_fetch_failed", error=str(exc))
                if not self._keys:
                    raise ServiceUnavailable("Unable to load token verification keys") from exc
                return
            self._keys = {k["kid"]: RSAAlgorithm.from_jwk(k) for k in data.get("keys", [])}
            self._fetched_at = time.monotonic()

    async def _key_for(self, token: str) -> Any:
        if self._static_key is not None:
            return self._static_key
        try:
            kid = jwt.get_unverified_header(token).get("kid")
        except jwt.PyJWTError as exc:
            raise Unauthorized("Malformed token", code="invalid_token") from exc
        await self._refresh_jwks()
        if kid not in self._keys:
            await self._refresh_jwks(force=True)
        if kid not in self._keys:
            raise Unauthorized("Unknown signing key", code="invalid_token")
        return self._keys[kid]

    async def verify(self, token: str) -> TokenClaims:
        key = await self._key_for(token)
        try:
            payload = jwt.decode(
                token,
                key,
                algorithms=[ALGORITHM],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "sub", "jti"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise Unauthorized("Token expired", code="token_expired") from exc
        except jwt.PyJWTError as exc:
            raise Unauthorized("Invalid token", code="invalid_token") from exc
        try:
            return TokenClaims.model_validate(payload)
        except ValueError as exc:
            raise Unauthorized("Invalid token claims", code="invalid_token") from exc

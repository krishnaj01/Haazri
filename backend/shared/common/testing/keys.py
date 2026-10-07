"""A process-wide RSA key + issuer so tests can mint valid access tokens."""

import uuid
from datetime import timedelta
from functools import lru_cache

from common.security.jwt import (
    JWTIssuer,
    JWTVerifier,
    generate_rsa_private_key_pem,
    public_pem_from_private,
)
from common.security.rbac import Role, UserStatus

TEST_ISSUER = "attendance-auth"
TEST_AUDIENCE = "attendance-api"
TEST_KID = "test-key"


@lru_cache(maxsize=1)
def test_private_key_pem() -> str:
    return generate_rsa_private_key_pem()


def test_public_key_pem() -> str:
    return public_pem_from_private(test_private_key_pem())


def make_issuer(ttl: timedelta = timedelta(minutes=15)) -> JWTIssuer:
    return JWTIssuer(
        test_private_key_pem(), kid=TEST_KID, issuer=TEST_ISSUER, audience=TEST_AUDIENCE, ttl=ttl
    )


def make_verifier() -> JWTVerifier:
    return JWTVerifier(
        issuer=TEST_ISSUER, audience=TEST_AUDIENCE, public_key_pem=test_public_key_pem()
    )


def make_token(
    *,
    user_id: uuid.UUID | None = None,
    role: Role | None = Role.STUDENT,
    status: UserStatus = UserStatus.ACTIVE,
    email: str | None = None,
    ttl: timedelta = timedelta(minutes=15),
) -> str:
    uid = user_id or uuid.uuid4()
    return make_issuer(ttl).issue(
        user_id=uid, email=email or f"{uid.hex[:8]}@iitbhilai.ac.in", role=role, status=status
    )


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}

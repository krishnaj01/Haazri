import uuid
from datetime import timedelta

import httpx
import pytest
import respx

from common.errors import ServiceUnavailable, Unauthorized
from common.security.jwt import JWTIssuer, JWTVerifier, generate_rsa_private_key_pem
from common.security.rbac import Role, UserStatus

JWKS = "http://auth/.well-known/jwks.json"


def issuer(kid: str = "k1", key: str | None = None, ttl: int = 300) -> JWTIssuer:
    return JWTIssuer(
        key or generate_rsa_private_key_pem(),
        kid=kid,
        issuer="iss",
        audience="aud",
        ttl=timedelta(seconds=ttl),
    )


def token(i: JWTIssuer) -> str:
    return i.issue(
        user_id=uuid.uuid4(), email="a@iitbhilai.ac.in", role=Role.STUDENT, status=UserStatus.ACTIVE
    )


@respx.mock
async def test_jwks_verification_and_cache() -> None:
    i = issuer()
    route = respx.get(JWKS).mock(return_value=httpx.Response(200, json=i.jwks()))
    v = JWTVerifier(issuer="iss", audience="aud", jwks_url=JWKS)
    for _ in range(3):
        claims = await v.verify(token(i))
        assert claims.role == Role.STUDENT
    assert route.call_count == 1  # cached


@respx.mock
async def test_key_rotation_triggers_refresh() -> None:
    old, new = issuer("old"), issuer("new")
    route = respx.get(JWKS).mock(
        side_effect=[httpx.Response(200, json=old.jwks()), httpx.Response(200, json=new.jwks())]
    )
    v = JWTVerifier(issuer="iss", audience="aud", jwks_url=JWKS)
    await v.verify(token(old))
    v._fetched_at -= 60  # past the forced-refresh throttle
    await v.verify(token(new))
    assert route.call_count == 2


@respx.mock
async def test_unknown_kid_rejected() -> None:
    respx.get(JWKS).mock(return_value=httpx.Response(200, json=issuer("k1").jwks()))
    v = JWTVerifier(issuer="iss", audience="aud", jwks_url=JWKS)
    with pytest.raises(Unauthorized, match="Unknown signing key"):
        await v.verify(token(issuer("other")))


@respx.mock
async def test_jwks_unavailable_without_cache() -> None:
    respx.get(JWKS).mock(side_effect=httpx.ConnectError("down"))
    v = JWTVerifier(issuer="iss", audience="aud", jwks_url=JWKS)
    with pytest.raises(ServiceUnavailable):
        await v.verify(token(issuer()))


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [({"issuer": "other"}, "invalid_token"), ({"audience": "other"}, "invalid_token")],
)
async def test_issuer_audience_enforced(kwargs, code) -> None:
    key = generate_rsa_private_key_pem()
    i = issuer(key=key)
    v = JWTVerifier(
        **({"issuer": "iss", "audience": "aud"} | kwargs), public_key_pem=i.public_key_pem()
    )
    with pytest.raises(Unauthorized) as exc:
        await v.verify(token(i))
    assert exc.value.code == code


async def test_expired_and_malformed() -> None:
    i = issuer(ttl=-5)
    v = JWTVerifier(issuer="iss", audience="aud", public_key_pem=i.public_key_pem())
    with pytest.raises(Unauthorized) as exc:
        await v.verify(token(i))
    assert exc.value.code == "token_expired"
    jwks_v = JWTVerifier(issuer="iss", audience="aud", jwks_url=JWKS)
    with pytest.raises(Unauthorized):
        await jwks_v.verify("not-a-jwt")


def test_verifier_requires_a_key_source() -> None:
    with pytest.raises(ValueError):
        JWTVerifier(issuer="i", audience="a")

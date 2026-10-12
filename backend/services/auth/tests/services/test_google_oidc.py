import time
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from jwt.algorithms import RSAAlgorithm

from app.services.google_oidc import GOOGLE_JWKS_URL, GOOGLE_TOKEN_URL, GoogleOIDC
from common.errors import BadRequest, ServiceUnavailable
from common.security.jwt import generate_rsa_private_key_pem

CLIENT_ID = "client-123"


@pytest.fixture(scope="module")
def key():  # type: ignore[no-untyped-def]
    return serialization.load_pem_private_key(generate_rsa_private_key_pem().encode(), None)


@pytest.fixture
def oidc() -> GoogleOIDC:
    return GoogleOIDC(
        client_id=CLIENT_ID,
        client_secret="s",
        redirect_uri="https://x/cb",
        hosted_domain="iitbhilai.ac.in",
        http=httpx.AsyncClient(),
    )


def id_token(key, **overrides) -> str:  # type: ignore[no-untyped-def]
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "sub": "123",
        "iat": now,
        "exp": now + 300,
        "email": "Student@IITBhilai.ac.in",
        "email_verified": True,
        "hd": "iitbhilai.ac.in",
        "name": "A Student",
        "picture": "https://pic",
        "nonce": "n1",
    }
    claims.update(overrides)
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "k1"})


def mock_google(key, token: str | None, status: int = 200) -> None:  # type: ignore[no-untyped-def]
    jwk = RSAAlgorithm.to_jwk(key.public_key(), as_dict=True) | {"kid": "k1"}
    respx.get(GOOGLE_JWKS_URL).mock(return_value=httpx.Response(200, json={"keys": [jwk]}))
    body = {"id_token": token} if token else {}
    respx.post(GOOGLE_TOKEN_URL).mock(return_value=httpx.Response(status, json=body))


def test_authorization_url(oidc: GoogleOIDC) -> None:
    q = parse_qs(urlparse(oidc.authorization_url(state="s", nonce="n", code_challenge="c")).query)
    assert q["hd"] == ["iitbhilai.ac.in"] and q["code_challenge_method"] == ["S256"]
    assert q["scope"] == ["openid email profile"] and q["client_id"] == [CLIENT_ID]


@respx.mock
async def test_exchange_success(oidc, key) -> None:
    mock_google(key, id_token(key))
    ident = await oidc.exchange(code="c", code_verifier="v", nonce="n1")
    assert ident.email == "student@iitbhilai.ac.in"  # normalised to lowercase
    assert ident.hosted_domain == "iitbhilai.ac.in" and ident.email_verified
    token_call = next(c for c in respx.calls if c.request.method == "POST")
    assert "code_verifier=v" in token_call.request.content.decode()


@respx.mock
async def test_nonce_mismatch(oidc, key) -> None:
    mock_google(key, id_token(key, nonce="other"))
    with pytest.raises(BadRequest, match="nonce"):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")


@pytest.mark.parametrize("ahead", [2, 30])
@respx.mock
async def test_google_clock_slightly_ahead_is_accepted(oidc, key, ahead) -> None:
    # Regression: Google's clock was ~2s ahead of the container, so a fresh ID token was
    # rejected as "not yet valid (iat)" and every login bounced back to /login.
    mock_google(key, id_token(key, iat=int(time.time()) + ahead))
    ident = await oidc.exchange(code="c", code_verifier="v", nonce="n1")
    assert ident.email == "student@iitbhilai.ac.in"


@respx.mock
async def test_token_far_in_the_future_is_rejected(oidc, key) -> None:
    mock_google(key, id_token(key, iat=int(time.time()) + 600))
    with pytest.raises(BadRequest) as exc:
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")
    assert exc.value.code == "oidc_invalid_token"


@pytest.mark.parametrize("override", [{"aud": "someone-else"}, {"iss": "https://evil"}, {"exp": 1}])
@respx.mock
async def test_invalid_token_claims(oidc, key, override) -> None:
    mock_google(key, id_token(key, **override))
    with pytest.raises(BadRequest) as exc:
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")
    assert exc.value.code == "oidc_invalid_token"


@respx.mock
async def test_forged_signature(oidc, key) -> None:
    other = serialization.load_pem_private_key(generate_rsa_private_key_pem().encode(), None)
    mock_google(key, id_token(other))
    with pytest.raises(BadRequest):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")


@respx.mock
async def test_unknown_kid(oidc, key) -> None:
    mock_google(key, jwt.encode({"sub": "1"}, key, algorithm="RS256", headers={"kid": "nope"}))
    with pytest.raises(BadRequest):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")


@respx.mock
async def test_code_exchange_rejected(oidc, key) -> None:
    mock_google(key, None, status=400)
    with pytest.raises(BadRequest) as exc:
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")
    assert exc.value.code == "oidc_exchange_failed"


@respx.mock
async def test_missing_id_token(oidc, key) -> None:
    mock_google(key, None)
    with pytest.raises(BadRequest):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")


@respx.mock
async def test_google_unreachable(oidc) -> None:
    respx.post(GOOGLE_TOKEN_URL).mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(ServiceUnavailable):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")


@respx.mock
async def test_jwks_unreachable(oidc, key) -> None:
    respx.post(GOOGLE_TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"id_token": id_token(key)})
    )
    respx.get(GOOGLE_JWKS_URL).mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(ServiceUnavailable):
        await oidc.exchange(code="c", code_verifier="v", nonce="n1")

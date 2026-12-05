"""Google OpenID Connect (authorization code + PKCE) with a hosted-domain restriction."""

import time
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from common.errors import BadRequest, ServiceUnavailable

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - URL, not a secret
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
CLOCK_LEEWAY_SECONDS = 60
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")


@dataclass(frozen=True, slots=True)
class OIDCIdentity:
    sub: str
    email: str
    email_verified: bool
    hosted_domain: str | None
    name: str
    picture: str | None


class OIDCProvider(Protocol):
    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str: ...

    async def exchange(self, *, code: str, code_verifier: str, nonce: str) -> OIDCIdentity: ...


class GoogleOIDC:
    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        hosted_domain: str | None,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.hosted_domain = hosted_domain
        self._http = http or httpx.AsyncClient(timeout=10)
        self._keys: dict[str, Any] = {}
        self._keys_at = 0.0

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        if self.hosted_domain:
            # UI hint only — the real restriction is enforced on the verified ID token.
            params["hd"] = self.hosted_domain
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    async def _signing_key(self, kid: str) -> Any:
        if kid not in self._keys or time.monotonic() - self._keys_at > 3600:
            try:
                resp = await self._http.get(GOOGLE_JWKS_URL)
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise ServiceUnavailable("Google is unreachable", code="oidc_unavailable") from exc
            self._keys = {k["kid"]: RSAAlgorithm.from_jwk(k) for k in resp.json()["keys"]}
            self._keys_at = time.monotonic()
        if kid not in self._keys:
            raise BadRequest("Unknown Google signing key", code="oidc_invalid_token")
        return self._keys[kid]

    async def exchange(self, *, code: str, code_verifier: str, nonce: str) -> OIDCIdentity:
        try:
            resp = await self._http.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                    "code_verifier": code_verifier,
                },
            )
        except httpx.HTTPError as exc:
            raise ServiceUnavailable("Google is unreachable", code="oidc_unavailable") from exc
        if resp.status_code != 200:
            raise BadRequest("Authorization code exchange failed", code="oidc_exchange_failed")
        id_token = resp.json().get("id_token")
        if not id_token:
            raise BadRequest("No ID token returned", code="oidc_exchange_failed")

        try:
            kid = jwt.get_unverified_header(id_token)["kid"]
            claims = jwt.decode(
                id_token,
                await self._signing_key(kid),
                algorithms=["RS256"],
                audience=self.client_id,
                issuer=GOOGLE_ISSUERS,  # type: ignore[arg-type]
                # Google's clock can be a second or two ahead of ours (Docker Desktop's VM drifts);
                # without leeway a fresh token is rejected as "not yet valid (iat)".
                leeway=CLOCK_LEEWAY_SECONDS,
            )
        except (jwt.PyJWTError, KeyError) as exc:
            raise BadRequest("Invalid ID token", code="oidc_invalid_token") from exc
        if claims.get("nonce") != nonce:
            raise BadRequest("ID token nonce mismatch", code="oidc_invalid_token")
        return OIDCIdentity(
            sub=claims["sub"],
            email=claims.get("email", "").lower(),
            email_verified=bool(claims.get("email_verified")),
            hosted_domain=claims.get("hd"),
            name=claims.get("name") or claims.get("email", ""),
            picture=claims.get("picture"),
        )

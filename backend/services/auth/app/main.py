from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI

from app.api.v1.router import routers
from app.core.config import Settings, get_settings
from app.services.google_oidc import GoogleOIDC
from common.app_factory import create_service_app
from common.logging import get_logger
from common.security.jwt import JWTIssuer, JWTVerifier, generate_rsa_private_key_pem

log = get_logger(__name__)


def build_issuer(settings: Settings) -> JWTIssuer:
    # .env files store the PEM on one line with literal "\n" separators.
    key = settings.jwt_private_key.get_secret_value().replace("\\n", "\n")
    if not key:
        if settings.is_prod:
            raise RuntimeError("JWT_PRIVATE_KEY must be set in production")
        log.warning("jwt_private_key_missing_using_ephemeral_key")
        key = generate_rsa_private_key_pem()
    return JWTIssuer(
        key,
        kid=settings.jwt_kid,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        ttl=timedelta(minutes=settings.access_token_ttl_minutes),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not hasattr(app.state, "oidc"):
            app.state.oidc = GoogleOIDC(
                client_id=settings.google_client_id,
                client_secret=settings.google_client_secret.get_secret_value(),
                redirect_uri=settings.google_redirect_uri,
                hosted_domain=settings.allowed_domain,
            )
        yield

    app = create_service_app(
        settings, title="Auth Service", routers=routers, extra_lifespan=lifespan, version="1.0.0"
    )
    # The auth service verifies its own tokens with its own key — no JWKS round trip.
    issuer = build_issuer(settings)
    app.state.jwt_issuer = issuer
    app.state.jwt_verifier = JWTVerifier(
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        public_key_pem=issuer.public_key_pem(),
    )
    return app


app = create_app()

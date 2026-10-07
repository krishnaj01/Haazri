"""Base settings shared by every service. Each service subclasses this."""

import json
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, SecretStr
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split_csv(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        if value.startswith("["):
            return json.loads(value)
        return [v.strip() for v in value.split(",") if v.strip()]
    return value


# Env var lists are written as "a,b,c" (JSON arrays are accepted too).
CommaList = Annotated[list[str], NoDecode, BeforeValidator(_split_csv)]


class BaseServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    service_name: str = "service"
    environment: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"
    log_json: bool = False

    database_url: str = "postgresql+asyncpg://attendance:attendance@localhost:5432/attendance"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    redis_url: str = "redis://localhost:6379/0"

    # Service-to-service auth for /internal/* routes.
    internal_token: SecretStr = SecretStr("")

    # JWT verification (auth-service signs, everyone verifies).
    jwt_issuer: str = "attendance-auth"
    jwt_audience: str = "attendance-api"
    jwks_url: str = "http://auth:8000/.well-known/jwks.json"
    jwks_cache_seconds: int = 300
    # Optional static PEM public key; takes precedence over JWKS (used in tests/dev).
    jwt_public_key: str | None = None

    # CIDRs of proxies allowed to set X-Forwarded-For (nginx, the gateway's network).
    trusted_proxies: CommaList = Field(default_factory=list)

    cors_origins: CommaList = Field(default_factory=lambda: ["https://localhost:5173"])

    @property
    def is_prod(self) -> bool:
        return self.environment == "prod"

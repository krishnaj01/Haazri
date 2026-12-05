"""Base settings shared by every service. Each service subclasses this."""

import json
import os
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BeforeValidator, Field, SecretStr
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

from common.institution import Institution

# Path of the shared tunables file (backend/config/haazri.yaml). Unset = defaults + env only,
# which is what the test suites use.
CONFIG_ENV = "HAAZRI_CONFIG"


def _split_csv(value: Any) -> Any:
    if isinstance(value, str):
        value = value.strip()
        if value.startswith("["):
            return json.loads(value)
        return [v.strip() for v in value.split(",") if v.strip()]
    return value


# Env var lists are written as "a,b,c" (JSON arrays are accepted too).
CommaList = Annotated[list[str], NoDecode, BeforeValidator(_split_csv)]


def load_config_file(path: str | Path | None = None) -> dict[str, Any]:
    """The parsed YAML file named by ``HAAZRI_CONFIG`` (``{}`` when unset)."""
    target = path or os.environ.get(CONFIG_ENV)
    if not target:
        return {}
    data = yaml.safe_load(Path(target).read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{target}: expected a mapping at the top level")
    return data


class YamlSectionSource(PydanticBaseSettingsSource):
    """Values from the ``shared`` section plus the section named after the service, and the
    top-level ``institution`` section (every service gets it as ``settings.institution``).

    Precedence (highest first): constructor kwargs, environment, .env, this file, defaults.
    So the file holds the tunables and an env var can still override one for a deployment.
    """

    def __init__(self, settings_cls: type[BaseSettings]) -> None:
        super().__init__(settings_cls)
        data = load_config_file()
        service = settings_cls.model_fields["service_name"].default
        shared, own = data.get("shared") or {}, data.get(service) or {}
        for name, part in (("shared", shared), (service, own)):
            if not isinstance(part, dict):
                raise ValueError(f"{CONFIG_ENV}: section '{name}' must be a mapping")
        fields = set(settings_cls.model_fields)
        # `shared` applies to the services that have the setting; the own section must match.
        merged = {k: v for k, v in shared.items() if k in fields} | own
        unknown = set(own) - fields
        if unknown:
            raise ValueError(
                f"{CONFIG_ENV}: unknown setting(s) for {service}: {', '.join(sorted(unknown))}"
            )
        if (institution := data.get("institution")) is not None:
            if not isinstance(institution, dict):
                raise ValueError(f"{CONFIG_ENV}: section 'institution' must be a mapping")
            merged["institution"] = institution
        self._values = merged

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return self._values.get(field_name), field_name, False

    def __call__(self) -> dict[str, Any]:
        return dict(self._values)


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

    # The deploying college (top-level `institution` section of the config file; env
    # INSTITUTION='{"email_domains": [...], ...}' overrides it as JSON).
    institution: Institution = Field(default_factory=Institution)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            YamlSectionSource(settings_cls),
            file_secret_settings,
        )

    @property
    def is_prod(self) -> bool:
        return self.environment == "prod"

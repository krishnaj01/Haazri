from functools import lru_cache

from pydantic import Field, SecretStr

from common.config import BaseServiceSettings, CommaList


class Settings(BaseServiceSettings):
    service_name: str = "auth"

    # Google OIDC — only accounts in `allowed_domain` may sign in.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = "https://localhost/api/v1/auth/google/callback"
    allowed_domain: str = "iitbhilai.ac.in"
    bootstrap_admin_emails: CommaList = Field(default_factory=list)
    frontend_url: str = "https://localhost:5173"
    # Extra SPA origins allowed to start a login and be redirected back to (e.g. a second UI).
    frontend_origins: CommaList = Field(default_factory=list)

    # Token issuing (RS256). The private key must be shared by every auth replica.
    jwt_private_key: SecretStr = SecretStr("")
    jwt_kid: str = "auth-key-1"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    refresh_cookie_name: str = "refresh_token"
    refresh_cookie_path: str = "/api/v1/auth"
    cookie_secure: bool = True

    # WebAuthn relying party.
    webauthn_rp_id: str = "localhost"
    webauthn_rp_name: str = "IIT Bhilai Attendance"
    webauthn_origins: CommaList = Field(default_factory=lambda: ["https://localhost:5173"])
    webauthn_timeout_ms: int = 60000

    registration_window_hours: int = 24
    oauth_state_ttl_seconds: int = 600

    # Audit summary days are cut in the institute's time zone.
    report_timezone: str = "Asia/Kolkata"


@lru_cache
def get_settings() -> Settings:
    return Settings()

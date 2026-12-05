"""Google sign-in, first-login onboarding (role choice) and the `me` profile."""

import base64
import hashlib
import json
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import User
from app.repositories.devices import CredentialRepository
from app.repositories.users import UserRepository
from app.schemas.user import MeResponse
from app.services.google_oidc import OIDCIdentity, OIDCProvider
from app.services.tokens import SERVICE, TokenService
from common.audit import AuditEventType, write_audit
from common.errors import AppError, BadRequest, Conflict
from common.logging import get_logger
from common.redis import redis_guard
from common.security.rbac import Role, UserStatus, permissions_for
from common.time import utcnow

log = get_logger(__name__)

STATE_PREFIX = "oauth:state:"


def safe_next_path(value: str | None) -> str:
    """Only allow same-site relative paths (prevents open redirects)."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/"


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=")
    return verifier, challenge.decode()


@dataclass(slots=True)
class LoginResult:
    redirect_url: str
    refresh_token: str | None = None


class AuthFlowService:
    def __init__(
        self,
        db: AsyncSession,
        redis: Redis,
        settings: Settings,
        oidc: OIDCProvider,
        tokens: TokenService,
    ) -> None:
        self.db = db
        self.redis = redis
        self.settings = settings
        self.oidc = oidc
        self.tokens = tokens
        self.users = UserRepository(db)

    # ---- Google login -------------------------------------------------------------------
    def allowed_origin(self, origin: str | None) -> str:
        """The SPA to return to: an allow-listed origin, else the default frontend."""
        default = self.settings.frontend_url.rstrip("/")
        allowed = {default, *(o.rstrip("/") for o in self.settings.frontend_origins)}
        return origin.rstrip("/") if origin and origin.rstrip("/") in allowed else default

    async def begin_login(self, next_path: str | None, origin: str | None = None) -> str:
        state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        verifier, challenge = pkce_pair()
        payload = json.dumps(
            {
                "nonce": nonce,
                "verifier": verifier,
                "next": safe_next_path(next_path),
                "origin": self.allowed_origin(origin),
            }
        )
        async with redis_guard():
            await self.redis.set(
                STATE_PREFIX + state, payload, ex=self.settings.oauth_state_ttl_seconds
            )
        return self.oidc.authorization_url(state=state, nonce=nonce, code_challenge=challenge)

    def _frontend(self, path: str, origin: str | None = None, **params: str) -> str:
        query = f"?{urlencode(params)}" if params else ""
        return f"{origin or self.settings.frontend_url.rstrip('/')}{path}{query}"

    def _domain_allowed(self, ident: OIDCIdentity) -> bool:
        # Both the Workspace (`hd`) and the address itself must belong to the institution
        # (or, in dev/test only, the exact address is listed in `test_login_emails`).
        institution = self.settings.institution
        if ident.email_verified and self.settings.is_test_login(ident.email):
            return True
        return (
            ident.email_verified
            and (ident.hosted_domain or "").lower() in institution.email_domains
            and institution.email_allowed(ident.email)
        )

    async def complete_login(
        self, *, code: str | None, state: str | None, error: str | None, user_agent: str | None
    ) -> LoginResult:
        if error or not code or not state:
            return LoginResult(self._frontend("/login", error=error or "oauth_cancelled"))
        async with redis_guard():
            raw_state = await self.redis.getdel(STATE_PREFIX + state)
        if not raw_state:
            log.warning("google_login_failed", code="invalid_state")
            return LoginResult(self._frontend("/login", error="invalid_state"))
        saved = json.loads(raw_state)
        origin = self.allowed_origin(saved.get("origin"))
        origin = self.allowed_origin(saved.get("origin"))

        try:
            ident = await self.oidc.exchange(
                code=code, code_verifier=saved["verifier"], nonce=saved["nonce"]
            )
        except AppError as exc:
            log.warning(
                "google_login_failed", code=exc.code, reason=exc.message, cause=repr(exc.__cause__)
            )
            return LoginResult(self._frontend("/login", origin, error=exc.code))

        if not self._domain_allowed(ident):
            write_audit(
                self.db,
                AuditEventType.LOGIN_DENIED_DOMAIN,
                service=SERVICE,
                metadata={"email": ident.email, "hd": ident.hosted_domain},
            )
            await self.db.commit()
            return LoginResult(self._frontend("/login", origin, error="domain_not_allowed"))

        user = await self._upsert_user(ident)
        raw, _ = self.tokens.new_refresh(user, user_agent=user_agent)
        write_audit(
            self.db,
            AuditEventType.USER_LOGGED_IN,
            service=SERVICE,
            actor_id=user.id,
            actor_role=user.role,
            entity_type="user",
            entity_id=user.id,
        )
        await self.db.commit()
        return LoginResult(self._frontend("/auth/callback", origin, next=saved["next"]), raw)

    async def _upsert_user(self, ident: OIDCIdentity) -> User:
        user = await self.users.by_google_sub(ident.sub) or await self.users.by_email(ident.email)
        if user is None:
            user = self.users.add(
                User(email=ident.email, name=ident.name, status=UserStatus.ONBOARDING)
            )
        user.google_sub = ident.sub
        user.name = ident.name or user.name
        user.avatar_url = ident.picture
        user.last_login_at = utcnow()
        if ident.email in {e.lower() for e in self.settings.bootstrap_admin_emails}:
            user.role, user.status = Role.ADMIN, UserStatus.ACTIVE
        await self.db.flush()
        return user

    # ---- Onboarding -----------------------------------------------------------------------
    async def register(self, user_id: object, role: Role) -> User:
        user = await self.users.get_or_404(user_id, for_update=True)  # type: ignore[arg-type]
        if user.status != UserStatus.ONBOARDING:
            raise Conflict("Role already chosen", code="already_registered")
        if role not in (Role.STUDENT, Role.PROFESSOR):
            raise BadRequest("Invalid role", code="invalid_role")
        user.role = role
        user.status = UserStatus.ACTIVE if role == Role.STUDENT else UserStatus.PENDING_APPROVAL
        write_audit(
            self.db,
            AuditEventType.USER_REGISTERED,
            service=SERVICE,
            actor_id=user.id,
            actor_role=role,
            entity_type="user",
            entity_id=user.id,
            metadata={"role": role.value, "status": user.status.value},
        )
        await self.db.commit()
        return user

    async def me(self, user: User) -> MeResponse:
        has_device = False
        if user.role == Role.STUDENT:
            has_device = await CredentialRepository(self.db).active_for(user.id) is not None
        return MeResponse.model_validate(
            {
                **{f: getattr(user, f) for f in MeResponse.model_fields if hasattr(user, f)},
                "permissions": sorted(p.value for p in permissions_for(user.role)),
                "has_active_device": has_device,
            }
        )

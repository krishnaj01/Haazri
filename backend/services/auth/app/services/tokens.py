"""Access tokens (short-lived JWT) and rotating opaque refresh tokens."""

import hashlib
import secrets
import uuid
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import RefreshToken, User
from app.repositories.tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from common.audit import AuditEventType, write_audit
from common.errors import Unauthorized
from common.security.jwt import JWTIssuer
from common.time import utcnow

SERVICE = "auth"


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class TokenService:
    def __init__(self, db: AsyncSession, issuer: JWTIssuer, settings: Settings) -> None:
        self.db = db
        self.issuer = issuer
        self.settings = settings
        self.tokens = RefreshTokenRepository(db)
        self.users = UserRepository(db)

    @property
    def access_ttl_seconds(self) -> int:
        return int(self.issuer.ttl.total_seconds())

    def access_token(self, user: User) -> str:
        return self.issuer.issue(
            user_id=user.id, email=user.email, role=user.role, status=user.status
        )

    def new_refresh(
        self, user: User, *, family_id: uuid.UUID | None = None, user_agent: str | None = None
    ) -> tuple[str, RefreshToken]:
        raw = secrets.token_urlsafe(48)
        row = RefreshToken(
            id=uuid.uuid4(),
            user_id=user.id,
            family_id=family_id or uuid.uuid4(),
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(days=self.settings.refresh_token_ttl_days),
            user_agent=(user_agent or "")[:300] or None,
        )
        self.tokens.add(row)
        return raw, row

    async def rotate(self, raw: str | None, *, user_agent: str | None = None) -> tuple[User, str]:
        """Exchange a refresh token for a new one. Reuse of a rotated token kills its family."""
        if not raw:
            raise Unauthorized("No refresh token", code="refresh_missing")
        current = await self.tokens.by_hash(hash_token(raw), for_update=True)
        now = utcnow()
        if current is None:
            raise Unauthorized("Invalid refresh token", code="refresh_invalid")
        if current.revoked_at is not None:
            await self.tokens.revoke_family(current.family_id, now)
            write_audit(
                self.db,
                AuditEventType.REFRESH_TOKEN_REUSE,
                service=SERVICE,
                actor_id=current.user_id,
                entity_type="refresh_token_family",
                entity_id=current.family_id,
            )
            await self.db.commit()
            raise Unauthorized("Refresh token reuse detected", code="refresh_reused")
        if current.expires_at <= now:
            raise Unauthorized("Refresh token expired", code="refresh_expired")

        user = await self.users.get_or_404(current.user_id)
        new_raw, new_row = self.new_refresh(
            user, family_id=current.family_id, user_agent=user_agent
        )
        current.revoked_at = now
        current.replaced_by = new_row.id
        await self.db.commit()
        return user, new_raw

    async def revoke(self, raw: str | None) -> None:
        if not raw:
            return
        row = await self.tokens.by_hash(hash_token(raw), for_update=True)
        if row is not None:
            await self.tokens.revoke_family(row.family_id, utcnow())
            await self.db.commit()

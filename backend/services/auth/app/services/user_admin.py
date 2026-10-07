"""Admin user management: professor approval, suspension and dashboard stats."""

import uuid
from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.repositories.devices import DeviceRequestRepository
from app.repositories.tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.schemas.admin import AdminStats
from app.services.tokens import SERVICE
from common.audit import AuditEventType, write_audit
from common.errors import BadRequest, Conflict
from common.security.deps import CurrentUser
from common.security.rbac import Role, UserStatus
from common.time import utcnow


class UserAdminService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)

    async def _transition(
        self,
        actor: CurrentUser,
        user_id: uuid.UUID,
        *,
        allowed_from: set[UserStatus],
        to: UserStatus,
        event: AuditEventType,
        reason: str | None,
        guard: Callable[[User], None] | None = None,
        revoke_sessions: bool = False,
    ) -> User:
        if user_id == actor.id:
            raise BadRequest("You cannot change your own account status", code="self_action")
        user = await self.users.get_or_404(user_id, for_update=True)
        if guard:
            guard(user)
        if user.status not in allowed_from:
            raise Conflict(
                f"Cannot move a {user.status.value} account to {to.value}",
                code="invalid_status_transition",
            )
        user.status = to
        user.status_reason = reason
        if to == UserStatus.ACTIVE and user.role == Role.PROFESSOR and user.approved_at is None:
            user.approved_by, user.approved_at = actor.id, utcnow()
        if revoke_sessions:
            await self.tokens.revoke_all_for_user(user.id, utcnow())
        write_audit(
            self.db,
            event,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type="user",
            entity_id=user.id,
            metadata={"reason": reason, "to": to.value},
        )
        await self.db.commit()
        return user

    @staticmethod
    def _must_be_professor(user: User) -> None:
        if user.role != Role.PROFESSOR:
            raise BadRequest("Only professor accounts need approval", code="not_a_professor")

    @staticmethod
    def _not_admin(user: User) -> None:
        if user.role == Role.ADMIN:
            raise BadRequest("Admin accounts cannot be suspended here", code="cannot_modify_admin")

    async def approve(self, actor: CurrentUser, user_id: uuid.UUID) -> User:
        return await self._transition(
            actor,
            user_id,
            allowed_from={UserStatus.PENDING_APPROVAL},
            to=UserStatus.ACTIVE,
            event=AuditEventType.PROFESSOR_APPROVED,
            reason=None,
            guard=self._must_be_professor,
        )

    async def reject(self, actor: CurrentUser, user_id: uuid.UUID, reason: str | None) -> User:
        return await self._transition(
            actor,
            user_id,
            allowed_from={UserStatus.PENDING_APPROVAL},
            to=UserStatus.REJECTED,
            event=AuditEventType.PROFESSOR_REJECTED,
            reason=reason,
            guard=self._must_be_professor,
            revoke_sessions=True,
        )

    async def suspend(self, actor: CurrentUser, user_id: uuid.UUID, reason: str | None) -> User:
        return await self._transition(
            actor,
            user_id,
            allowed_from={UserStatus.ACTIVE, UserStatus.PENDING_APPROVAL},
            to=UserStatus.SUSPENDED,
            event=AuditEventType.USER_SUSPENDED,
            reason=reason,
            guard=self._not_admin,
            revoke_sessions=True,
        )

    async def reactivate(self, actor: CurrentUser, user_id: uuid.UUID) -> User:
        return await self._transition(
            actor,
            user_id,
            allowed_from={UserStatus.SUSPENDED, UserStatus.REJECTED},
            to=UserStatus.ACTIVE,
            event=AuditEventType.USER_REACTIVATED,
            reason=None,
            guard=self._not_admin,
        )

    async def stats(self) -> AdminStats:
        return AdminStats(
            users_by_role=await self.users.count_by_role(),
            pending_professors=await self.users.count_status(
                UserStatus.PENDING_APPROVAL, Role.PROFESSOR
            ),
            pending_device_requests=await DeviceRequestRepository(self.db).count_pending(),
            suspended_users=await self.users.count_status(UserStatus.SUSPENDED),
        )

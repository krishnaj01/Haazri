"""FastAPI dependencies for authentication and RBAC enforcement.

Usage:
    @router.post("/sessions")
    async def create(user: CurrentUser = Depends(require_permissions(Permission.SESSION_CREATE))):
        ...
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from common.errors import Forbidden, Unauthorized
from common.security.jwt import JWTVerifier
from common.security.rbac import Permission, Role, UserStatus, permissions_for

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class CurrentUser:
    id: UUID
    email: str
    role: Role | None
    status: UserStatus

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_for(self.role)

    def has(self, *perms: Permission) -> bool:
        return all(p in self.permissions for p in perms)

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN


def get_jwt_verifier(request: Request) -> JWTVerifier:
    verifier: JWTVerifier = request.app.state.jwt_verifier
    return verifier


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    verifier: JWTVerifier = Depends(get_jwt_verifier),
) -> CurrentUser:
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials:
        raise Unauthorized("Missing bearer token", code="missing_token")
    claims = await verifier.verify(creds.credentials)
    return CurrentUser(id=claims.sub, email=claims.email, role=claims.role, status=claims.status)


_STATUS_ERRORS = {
    UserStatus.ONBOARDING: ("onboarding_required", "Complete onboarding first"),
    UserStatus.PENDING_APPROVAL: ("pending_approval", "Your account is awaiting admin approval"),
    UserStatus.REJECTED: ("account_rejected", "Your account request was rejected"),
    UserStatus.SUSPENDED: ("account_suspended", "Your account is suspended"),
}


async def require_active(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.status != UserStatus.ACTIVE:
        code, message = _STATUS_ERRORS.get(user.status, ("inactive", "Account is not active"))
        raise Forbidden(message, code=code)
    return user


def require_permissions(*perms: Permission) -> Callable[..., Awaitable[CurrentUser]]:
    async def dependency(user: CurrentUser = Depends(require_active)) -> CurrentUser:
        if not user.has(*perms):
            raise Forbidden(code="insufficient_permissions")
        return user

    return dependency


def require_roles(*roles: Role) -> Callable[..., Awaitable[CurrentUser]]:
    async def dependency(user: CurrentUser = Depends(require_active)) -> CurrentUser:
        if user.role not in roles:
            raise Forbidden(code="insufficient_role")
        return user

    return dependency


def permitted(*perms: Permission) -> Any:
    """Annotated alias: `Reviewer = permitted(Permission.DEVICE_REVIEW)` then `user: Reviewer`."""
    return Annotated[CurrentUser, Depends(require_permissions(*perms))]

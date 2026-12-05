"""Admin uploads create users before their first sign-in (role preset, all-or-nothing).

Every row is checked first; if any row fails nothing is written and every error is returned.
On first Google sign-in the user is matched by email and skips the role picker. Uploaded
professors are ACTIVE immediately — the admin who uploaded them vouches for them. Uploads carry
no personal data: the name is the email's local part until Google supplies the real one.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import User
from app.schemas.provision import (
    ProvisionError,
    ProvisionRequest,
    ProvisionResponse,
    ProvisionResult,
)
from app.services.tokens import SERVICE
from common.audit import AuditEventType, write_audit
from common.security.rbac import Role, UserStatus
from common.time import utcnow


class ProvisioningService:
    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def by_emails(self, emails: list[str]) -> list[User]:
        wanted = {e.strip().lower() for e in emails if e.strip()}
        if not wanted:
            return []
        return list(await self.db.scalars(select(User).where(func.lower(User.email).in_(wanted))))

    async def provision(self, body: ProvisionRequest) -> ProvisionResponse:
        institution = self.settings.institution
        domains = ", ".join("@" + d for d in institution.email_domains) or "(none configured)"
        emails = [u.email.strip().lower() for u in body.users]
        existing = {u.email.lower(): u for u in await self._lock(emails)}
        errors: list[ProvisionError] = []
        plan: list[tuple[int, str, Role, User | None, str]] = []
        seen: set[str] = set()

        for i, (row, email) in enumerate(zip(body.users, emails, strict=True)):

            def err(code: str, message: str, i: int = i, email: str = email) -> None:
                errors.append(ProvisionError(index=i, email=email, code=code, message=message))

            if not (institution.email_allowed(email) or self.settings.is_test_login(email)):
                err("email_domain_not_allowed", f"Email must end with {domains}")
                continue
            if email in seen:
                err("duplicate_email", "Email appears more than once")
                continue
            seen.add(email)
            user = existing.get(email)
            role = Role(row.role)
            if user is None:
                plan.append((i, email, role, None, "created"))
            elif user.role == Role.ADMIN:
                err("user_is_admin", "This account is an admin")
            elif user.role is not None and user.role != role:
                err("role_conflict", f"Already registered as {user.role.value}")
            elif user.status in (UserStatus.SUSPENDED, UserStatus.REJECTED):
                err("account_blocked", f"Account is {user.status.value}; reactivate it first")
            elif user.status == UserStatus.ACTIVE:
                plan.append((i, email, role, user, "unchanged"))
            else:  # ONBOARDING, or a professor still PENDING_APPROVAL
                plan.append((i, email, role, user, "activated"))

        if errors or body.dry_run:
            await self.db.rollback()
            results = [
                ProvisionResult(index=i, email=e, id=u.id if u else None, outcome=o)  # type: ignore[arg-type]
                for i, e, _, u, o in plan
            ]
            return ProvisionResponse(committed=False, results=results, errors=errors)

        now = utcnow()
        results = []
        for i, email, role, user, outcome in plan:
            if user is None:
                placeholder = email.split("@", 1)[0]  # replaced by the Google name at sign-in
                user = User(email=email, name=placeholder, role=role, status=UserStatus.ACTIVE)
                self.db.add(user)
            elif outcome == "activated":
                user.role, user.status = role, UserStatus.ACTIVE
            if outcome != "unchanged" and role == Role.PROFESSOR:
                user.approved_by, user.approved_at = body.actor_id, now
            await self.db.flush()
            if outcome != "unchanged":
                write_audit(
                    self.db,
                    AuditEventType.USER_PROVISIONED,
                    service=SERVICE,
                    actor_id=body.actor_id,
                    actor_role=body.actor_role,
                    entity_type="user",
                    entity_id=user.id,
                    metadata={"email": email, "role": role.value, "outcome": outcome},
                )
            results.append(ProvisionResult(index=i, email=email, id=user.id, outcome=outcome))  # type: ignore[arg-type]
        await self.db.commit()
        return ProvisionResponse(committed=True, results=results, errors=[])

    async def _lock(self, emails: list[str]) -> list[User]:
        wanted = list(set(emails))
        if not wanted:
            return []
        return list(
            await self.db.scalars(
                select(User).where(func.lower(User.email).in_(wanted)).with_for_update()
            )
        )

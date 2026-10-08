import uuid
from typing import Any

from sqlalchemy import Select, func, or_, select

from app.models import User
from common.repository import BaseRepository
from common.security.rbac import Role, UserStatus


class UserRepository(BaseRepository[User]):
    model = User
    not_found_code = "user_not_found"

    async def by_google_sub(self, sub: str) -> User | None:
        return await self.db.scalar(select(User).where(User.google_sub == sub))

    async def by_email(self, email: str) -> User | None:
        return await self.db.scalar(select(User).where(User.email == email.lower()))

    async def many(self, ids: list[uuid.UUID]) -> list[User]:
        if not ids:
            return []
        return list(await self.db.scalars(select(User).where(User.id.in_(ids))))

    def search(
        self, *, role: Role | None = None, status: UserStatus | None = None, q: str | None = None
    ) -> Select[Any]:
        stmt = select(User).order_by(User.created_at.desc())
        if role:
            stmt = stmt.where(User.role == role)
        if status:
            stmt = stmt.where(User.status == status)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(User.name).like(like), User.email.like(like)))
        return stmt

    async def reviewers(self) -> list[User]:
        """Active professors and admins — who a student may address a device request to."""
        return list(
            await self.db.scalars(
                select(User)
                .where(
                    User.role.in_([Role.PROFESSOR, Role.ADMIN]),
                    User.status == UserStatus.ACTIVE,
                )
                .order_by(User.role.desc(), func.lower(User.name))
            )
        )

    async def count_by_role(self) -> dict[str, int]:
        rows = await self.db.execute(select(User.role, func.count()).group_by(User.role))
        return {(r.value if r else "UNASSIGNED"): c for r, c in rows.all()}

    async def count_status(self, status: UserStatus, role: Role | None = None) -> int:
        stmt = select(func.count()).select_from(User).where(User.status == status)
        if role:
            stmt = stmt.where(User.role == role)
        return int(await self.db.scalar(stmt) or 0)

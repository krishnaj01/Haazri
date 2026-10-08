import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, func, select, update

from app.models import (
    CredentialStatus,
    DeviceChangeRequest,
    DeviceRequestStatus,
    RegistrationWindow,
    WebAuthnCredential,
)
from common.repository import BaseRepository


class CredentialRepository(BaseRepository[WebAuthnCredential]):
    model = WebAuthnCredential
    not_found_code = "device_not_found"

    async def active_for(
        self, student_id: uuid.UUID, *, for_update: bool = False
    ) -> WebAuthnCredential | None:
        stmt = select(WebAuthnCredential).where(
            WebAuthnCredential.student_id == student_id,
            WebAuthnCredential.status == CredentialStatus.ACTIVE,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return await self.db.scalar(stmt)

    async def by_credential_id(self, credential_id: str) -> WebAuthnCredential | None:
        return await self.db.scalar(
            select(WebAuthnCredential).where(WebAuthnCredential.credential_id == credential_id)
        )

    async def history(self, student_id: uuid.UUID) -> list[WebAuthnCredential]:
        return list(
            await self.db.scalars(
                select(WebAuthnCredential)
                .where(WebAuthnCredential.student_id == student_id)
                .order_by(WebAuthnCredential.registered_at.desc())
            )
        )

    async def count_for(self, student_id: uuid.UUID) -> int:
        return int(
            await self.db.scalar(
                select(func.count())
                .select_from(WebAuthnCredential)
                .where(WebAuthnCredential.student_id == student_id)
            )
            or 0
        )

    async def has_any(self, student_id: uuid.UUID) -> bool:
        return await self.count_for(student_id) > 0

    async def active_student_ids(self, student_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not student_ids:
            return set()
        rows = await self.db.scalars(
            select(WebAuthnCredential.student_id).where(
                WebAuthnCredential.student_id.in_(student_ids),
                WebAuthnCredential.status == CredentialStatus.ACTIVE,
            )
        )
        return set(rows)


class DeviceRequestRepository(BaseRepository[DeviceChangeRequest]):
    model = DeviceChangeRequest
    not_found_code = "device_request_not_found"

    async def pending_for(self, student_id: uuid.UUID) -> DeviceChangeRequest | None:
        return await self.db.scalar(
            select(DeviceChangeRequest).where(
                DeviceChangeRequest.student_id == student_id,
                DeviceChangeRequest.status == DeviceRequestStatus.PENDING,
            )
        )

    def search(self, reviewer_id: uuid.UUID, status: DeviceRequestStatus | None) -> Select[Any]:
        stmt = (
            select(DeviceChangeRequest)
            .where(DeviceChangeRequest.reviewer_id == reviewer_id)
            .order_by(DeviceChangeRequest.created_at.desc())
        )
        if status:
            stmt = stmt.where(DeviceChangeRequest.status == status)
        return stmt

    async def count_pending(self) -> int:
        return int(
            await self.db.scalar(
                select(func.count())
                .select_from(DeviceChangeRequest)
                .where(DeviceChangeRequest.status == DeviceRequestStatus.PENDING)
            )
            or 0
        )


class RegistrationWindowRepository(BaseRepository[RegistrationWindow]):
    model = RegistrationWindow

    async def open_for(
        self, student_id: uuid.UUID, now: datetime, *, for_update: bool = False
    ) -> RegistrationWindow | None:
        stmt = (
            select(RegistrationWindow)
            .where(
                RegistrationWindow.student_id == student_id,
                RegistrationWindow.used_at.is_(None),
                RegistrationWindow.expires_at > now,
            )
            .order_by(RegistrationWindow.expires_at.desc())
            .limit(1)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return await self.db.scalar(stmt)

    async def close_open(self, student_id: uuid.UUID, now: datetime) -> None:
        """Expire any still-open windows so only the newest one is usable."""
        await self.db.execute(
            update(RegistrationWindow)
            .where(
                RegistrationWindow.student_id == student_id,
                RegistrationWindow.used_at.is_(None),
                RegistrationWindow.expires_at > now,
            )
            .values(expires_at=now)
        )

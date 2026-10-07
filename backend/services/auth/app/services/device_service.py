"""Device lifecycle: history, change requests, revocation and registration windows (PDF §7)."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import (
    CredentialStatus,
    DeviceChangeRequest,
    DeviceRequestStatus,
    RegistrationWindow,
    User,
)
from app.repositories.devices import (
    CredentialRepository,
    DeviceRequestRepository,
    RegistrationWindowRepository,
)
from app.repositories.users import UserRepository
from app.schemas.device import (
    CredentialOut,
    DeviceHistory,
    DeviceRequestOut,
    DeviceRequestWithStudent,
    MyDevices,
    RegistrationWindowOut,
)
from app.schemas.user import UserPublic
from app.services.tokens import SERVICE
from app.services.webauthn_service import WebAuthnService
from common.audit import AuditEventType, write_audit
from common.errors import BadRequest, Conflict
from common.pagination import PageParams
from common.security.deps import CurrentUser
from common.security.rbac import Role
from common.time import utcnow


class DeviceService:
    def __init__(self, db: AsyncSession, webauthn: WebAuthnService, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.webauthn = webauthn
        self.credentials = CredentialRepository(db)
        self.requests = DeviceRequestRepository(db)
        self.windows = RegistrationWindowRepository(db)
        self.users = UserRepository(db)

    def _audit(
        self, actor: CurrentUser, event: AuditEventType, entity: str, entity_id: Any, **meta: Any
    ) -> None:
        write_audit(
            self.db,
            event,
            service=SERVICE,
            actor_id=actor.id,
            actor_role=actor.role,
            entity_type=entity,
            entity_id=entity_id,
            metadata=meta,
        )

    async def _student(self, student_id: uuid.UUID, *, for_update: bool = False) -> User:
        user = await self.users.get_or_404(student_id, for_update=for_update)
        if user.role != Role.STUDENT:
            raise BadRequest("User is not a student", code="not_a_student")
        return user

    # ---- reads -----------------------------------------------------------------------------
    async def my_devices(self, student_id: uuid.UUID) -> MyDevices:
        student = await self._student(student_id)
        history = await self.credentials.history(student_id)
        active = next((c for c in history if c.status == CredentialStatus.ACTIVE), None)
        pending = await self.requests.pending_for(student_id)
        can_register, window = await self.webauthn.registration_eligibility(student_id)
        return MyDevices(
            devices_used=student.devices_used,
            active=CredentialOut.model_validate(active) if active else None,
            history=[CredentialOut.model_validate(c) for c in history],
            pending_request=DeviceRequestOut.model_validate(pending) if pending else None,
            open_window=RegistrationWindowOut.model_validate(window) if window else None,
            can_register=can_register,
        )

    async def history(self, student_id: uuid.UUID) -> DeviceHistory:
        student = await self._student(student_id)
        history = await self.credentials.history(student_id)
        active = next((c for c in history if c.status == CredentialStatus.ACTIVE), None)
        return DeviceHistory(
            student=UserPublic.model_validate(student),
            devices_used=student.devices_used,
            active=CredentialOut.model_validate(active) if active else None,
            history=[CredentialOut.model_validate(c) for c in history],
        )

    async def list_requests(
        self, status: DeviceRequestStatus | None, params: PageParams
    ) -> tuple[list[DeviceRequestWithStudent], int]:
        rows, total = await self.requests.page(self.requests.search(status), params)
        students = {u.id: u for u in await self.users.many(list({r.student_id for r in rows}))}
        items = [
            DeviceRequestWithStudent(
                **DeviceRequestOut.model_validate(r).model_dump(),
                student=UserPublic.model_validate(students[r.student_id]),
                devices_used=students[r.student_id].devices_used,
            )
            for r in rows
            if r.student_id in students
        ]
        return items, total

    # ---- student actions -----------------------------------------------------------------
    async def create_request(self, actor: CurrentUser, reason: str) -> DeviceChangeRequest:
        await self._student(actor.id, for_update=True)
        if await self.requests.pending_for(actor.id):
            raise Conflict(
                "You already have a pending device change request", code="request_pending"
            )
        req = self.requests.add(DeviceChangeRequest(student_id=actor.id, reason=reason))
        await self.db.flush()
        # A request alone never revokes the current credential (PDF §7.3).
        self._audit(
            actor, AuditEventType.DEVICE_CHANGE_REQUESTED, "device_request", req.id, reason=reason
        )
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "You already have a pending device change request", code="request_pending"
            ) from exc
        return req

    # ---- reviewer actions (professor / admin) ----------------------------------------------
    async def _revoke_active(self, actor: CurrentUser, student_id: uuid.UUID, reason: str) -> None:
        cred = await self.credentials.active_for(student_id, for_update=True)
        if cred is None:
            return
        cred.status = CredentialStatus.REVOKED
        cred.revoked_at = utcnow()
        cred.revoked_by = actor.id
        cred.revocation_reason = reason
        self._audit(
            actor,
            AuditEventType.DEVICE_REVOKED,
            "credential",
            cred.credential_id,
            student_id=str(student_id),
            reason=reason,
        )

    async def _open_window(
        self, actor: CurrentUser, student_id: uuid.UUID, hours: int | None, reason: str | None
    ) -> RegistrationWindow:
        now = utcnow()
        await self.windows.close_open(student_id, now)
        window = self.windows.add(
            RegistrationWindow(
                student_id=student_id,
                opened_by=actor.id,
                opened_at=now,
                expires_at=now + timedelta(hours=hours or self.settings.registration_window_hours),
                reason=reason,
            )
        )
        await self.db.flush()
        self._audit(
            actor,
            AuditEventType.REGISTRATION_WINDOW_OPENED,
            "registration_window",
            window.id,
            student_id=str(student_id),
            expires_at=window.expires_at.isoformat(),
        )
        return window

    async def _pending_request(self, request_id: uuid.UUID) -> DeviceChangeRequest:
        req = await self.requests.get_or_404(request_id, for_update=True)
        if req.status != DeviceRequestStatus.PENDING:
            raise Conflict("Request has already been reviewed", code="request_already_reviewed")
        return req

    async def approve(
        self, actor: CurrentUser, request_id: uuid.UUID, note: str | None
    ) -> DeviceChangeRequest:
        """Revoke the old credential and open a registration window — one transaction."""
        req = await self._pending_request(request_id)
        await self._revoke_active(actor, req.student_id, note or "Device change approved")
        await self._open_window(actor, req.student_id, None, f"Device change request {req.id}")
        req.status = DeviceRequestStatus.APPROVED
        req.reviewed_by, req.reviewed_at, req.review_note = actor.id, utcnow(), note
        self._audit(
            actor,
            AuditEventType.DEVICE_CHANGE_APPROVED,
            "device_request",
            req.id,
            student_id=str(req.student_id),
        )
        await self.db.commit()
        return req

    async def reject(
        self, actor: CurrentUser, request_id: uuid.UUID, note: str | None
    ) -> DeviceChangeRequest:
        req = await self._pending_request(request_id)
        req.status = DeviceRequestStatus.REJECTED
        req.reviewed_by, req.reviewed_at, req.review_note = actor.id, utcnow(), note
        self._audit(
            actor,
            AuditEventType.DEVICE_CHANGE_REJECTED,
            "device_request",
            req.id,
            student_id=str(req.student_id),
        )
        await self.db.commit()
        return req

    async def revoke(self, actor: CurrentUser, credential_row_id: uuid.UUID, reason: str) -> None:
        cred = await self.credentials.get_or_404(credential_row_id, for_update=True)
        if cred.status != CredentialStatus.ACTIVE:
            raise Conflict("Device is already revoked", code="already_revoked")
        await self._revoke_active(actor, cred.student_id, reason)
        await self.db.commit()

    async def open_window(
        self, actor: CurrentUser, student_id: uuid.UUID, hours: int | None, reason: str | None
    ) -> RegistrationWindow:
        await self._student(student_id, for_update=True)
        if await self.credentials.active_for(student_id):
            raise Conflict(
                "Revoke the active device before opening a window", code="device_still_active"
            )
        window = await self._open_window(actor, student_id, hours, reason)
        await self.db.commit()
        return window

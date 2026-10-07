"""WebAuthn ceremonies (py_webauthn). User verification (biometric/PIN) is always required."""

import json
import uuid
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.core.config import Settings
from app.models import CredentialStatus, RegistrationWindow, User, WebAuthnCredential
from app.repositories.devices import CredentialRepository, RegistrationWindowRepository
from app.repositories.users import UserRepository
from app.services.tokens import SERVICE
from common.audit import AuditEventType, write_audit
from common.errors import BadRequest, Conflict, Forbidden
from common.redis import redis_guard
from common.security.rbac import Role
from common.time import utcnow

REG_CHALLENGE_PREFIX = "wa:reg:"


def _transports(values: list[str]) -> list[AuthenticatorTransport]:
    known = {t.value for t in AuthenticatorTransport}
    return [AuthenticatorTransport(v) for v in values if v in known]


class WebAuthnService:
    def __init__(self, db: AsyncSession, redis: Redis, settings: Settings) -> None:
        self.db = db
        self.redis = redis
        self.settings = settings
        self.credentials = CredentialRepository(db)
        self.windows = RegistrationWindowRepository(db)
        self.users = UserRepository(db)

    # ---- eligibility --------------------------------------------------------------------------
    async def registration_eligibility(
        self, student_id: uuid.UUID, *, for_update: bool = False
    ) -> tuple[bool, RegistrationWindow | None]:
        """First device is free; any later device needs an open, unused registration window."""
        if await self.credentials.active_for(student_id, for_update=for_update):
            return False, None
        window = await self.windows.open_for(student_id, utcnow(), for_update=for_update)
        if window:
            return True, window
        return not await self.credentials.has_any(student_id), None

    # ---- registration ---------------------------------------------------------------------------
    async def registration_options(self, student: User) -> dict[str, Any]:
        if student.role != Role.STUDENT:
            raise Forbidden("Only students register attendance devices", code="not_a_student")
        allowed, _ = await self.registration_eligibility(student.id)
        if not allowed:
            raise Conflict(
                "You already have a registered device. Request a device change instead.",
                code="registration_not_allowed",
            )
        options = generate_registration_options(
            rp_id=self.settings.webauthn_rp_id,
            rp_name=self.settings.webauthn_rp_name,
            user_id=student.id.bytes,
            user_name=student.email,
            user_display_name=student.name,
            timeout=self.settings.webauthn_timeout_ms,
            authenticator_selection=AuthenticatorSelectionCriteria(
                authenticator_attachment=AuthenticatorAttachment.PLATFORM,
                resident_key=ResidentKeyRequirement.PREFERRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
        )
        async with redis_guard():
            await self.redis.set(
                REG_CHALLENGE_PREFIX + str(student.id),
                bytes_to_base64url(options.challenge),
                ex=self.settings.webauthn_timeout_ms // 1000 + 30,
            )
        return json.loads(options_to_json(options))  # type: ignore[no-any-return]

    async def verify_registration(
        self, student: User, credential: dict[str, Any], device_label: str | None
    ) -> WebAuthnCredential:
        async with redis_guard():
            challenge = await self.redis.getdel(REG_CHALLENGE_PREFIX + str(student.id))
        if not challenge:
            raise BadRequest(
                "Registration challenge expired, start again", code="challenge_expired"
            )
        try:
            verified = verify_registration_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(challenge),
                expected_rp_id=self.settings.webauthn_rp_id,
                expected_origin=self.settings.webauthn_origins,
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, KeyError, TypeError) as exc:
            raise BadRequest(
                f"Registration verification failed: {exc}", code="webauthn_invalid"
            ) from exc

        # Serialise concurrent attempts per student, then re-check eligibility under lock.
        locked = await self.users.get_or_404(student.id, for_update=True)
        allowed, window = await self.registration_eligibility(student.id, for_update=True)
        if not allowed:
            raise Conflict("Device registration is not allowed", code="registration_not_allowed")
        credential_id = bytes_to_base64url(verified.credential_id)
        if await self.credentials.by_credential_id(credential_id):
            raise Conflict("This credential is already registered", code="credential_exists")

        now = utcnow()
        row = self.credentials.add(
            WebAuthnCredential(
                student_id=student.id,
                credential_id=credential_id,
                public_key=verified.credential_public_key,
                aaguid=verified.aaguid,
                sign_count=verified.sign_count,
                transports=list(credential.get("response", {}).get("transports") or []),
                device_type=verified.credential_device_type.value,
                backed_up=verified.credential_backed_up,
                device_label=device_label,
                status=CredentialStatus.ACTIVE,
                registered_at=now,
            )
        )
        if window:
            window.used_at = now
        locked.devices_used += 1
        write_audit(
            self.db,
            AuditEventType.DEVICE_REGISTERED,
            service=SERVICE,
            actor_id=student.id,
            actor_role=Role.STUDENT,
            entity_type="credential",
            entity_id=row.credential_id,
            metadata={"via_window": str(window.id) if window else None, "label": device_label},
        )
        try:
            await self.db.commit()
        except IntegrityError as exc:
            await self.db.rollback()
            raise Conflict(
                "This credential is already registered", code="credential_exists"
            ) from exc
        return row

    # ---- assertion (called internally by attendance-service) --------------------------------
    async def assertion_options(self, student_id: uuid.UUID) -> tuple[dict[str, Any], str]:
        cred = await self.credentials.active_for(student_id)
        if cred is None:
            raise Forbidden("No active attendance device registered", code="no_active_device")
        options = generate_authentication_options(
            rp_id=self.settings.webauthn_rp_id,
            timeout=self.settings.webauthn_timeout_ms,
            allow_credentials=[
                PublicKeyCredentialDescriptor(
                    id=base64url_to_bytes(cred.credential_id),
                    transports=_transports(cred.transports),
                )
            ],
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        return json.loads(options_to_json(options)), bytes_to_base64url(options.challenge)

    async def verify_assertion(
        self, student_id: uuid.UUID, credential: dict[str, Any], expected_challenge: str
    ) -> WebAuthnCredential:
        cred_id = str(credential.get("rawId") or credential.get("id") or "")
        cred = await self.credentials.by_credential_id(cred_id)
        if cred is None or cred.student_id != student_id:
            raise Forbidden(
                "Credential is not registered to this student", code="credential_mismatch"
            )
        if cred.status != CredentialStatus.ACTIVE:
            raise Forbidden("This device has been revoked", code="credential_revoked")
        try:
            verified = verify_authentication_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(expected_challenge),
                expected_rp_id=self.settings.webauthn_rp_id,
                expected_origin=self.settings.webauthn_origins,
                credential_public_key=cred.public_key,
                credential_current_sign_count=cred.sign_count,
                require_user_verification=True,
            )
        except WebAuthnException as exc:
            if "sign count" in str(exc).lower():
                write_audit(
                    self.db,
                    AuditEventType.CLONE_SUSPECTED,
                    service=SERVICE,
                    actor_id=student_id,
                    entity_type="credential",
                    entity_id=cred.credential_id,
                    metadata={"stored_sign_count": cred.sign_count},
                )
                await self.db.commit()
                raise Forbidden("Authenticator counter regressed", code="clone_suspected") from exc
            raise Forbidden(
                f"Assertion verification failed: {exc}", code="webauthn_invalid"
            ) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise BadRequest("Malformed assertion", code="webauthn_invalid") from exc

        cred.sign_count = verified.new_sign_count
        cred.last_used_at = utcnow()
        await self.db.commit()
        return cred

"""Service-to-service endpoints. Never routed by the gateway; require X-Internal-Token."""

import uuid

from fastapi import APIRouter, Depends

from app.core.deps import DbSession, SettingsDep, WebAuthnSvc
from app.repositories.users import UserRepository
from app.schemas.admin import UserLookupRequest
from app.schemas.provision import EmailLookupRequest, ProvisionRequest, ProvisionResponse
from app.schemas.user import UserPublic
from app.schemas.webauthn import (
    AssertionOptionsRequest,
    AssertionOptionsResponse,
    AssertionVerifyRequest,
    AssertionVerifyResponse,
)
from app.services.provisioning import ProvisioningService
from common.internal import require_internal

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal)])


@router.post("/webauthn/assertion/options", response_model=AssertionOptionsResponse)
async def assertion_options(
    body: AssertionOptionsRequest, svc: WebAuthnSvc
) -> AssertionOptionsResponse:
    options, challenge = await svc.assertion_options(body.student_id)
    return AssertionOptionsResponse(options=options, challenge=challenge)


@router.post("/webauthn/assertion/verify", response_model=AssertionVerifyResponse)
async def assertion_verify(
    body: AssertionVerifyRequest, svc: WebAuthnSvc
) -> AssertionVerifyResponse:
    cred = await svc.verify_assertion(body.student_id, body.credential, body.expected_challenge)
    return AssertionVerifyResponse(credential_id=cred.id, sign_count=cred.sign_count)


@router.get("/users/{user_id}", response_model=UserPublic)
async def get_user(user_id: uuid.UUID, db: DbSession) -> UserPublic:
    return UserPublic.model_validate(await UserRepository(db).get_or_404(user_id))


@router.post("/users/lookup", response_model=list[UserPublic])
async def lookup_users(body: UserLookupRequest, db: DbSession) -> list[UserPublic]:
    return [UserPublic.model_validate(u) for u in await UserRepository(db).many(body.ids)]


@router.post("/users/by-emails", response_model=list[UserPublic])
async def users_by_emails(
    body: EmailLookupRequest, db: DbSession, settings: SettingsDep
) -> list[UserPublic]:
    users = await ProvisioningService(db, settings).by_emails(body.emails)
    return [UserPublic.model_validate(u) for u in users]


@router.post("/users/provision", response_model=ProvisionResponse)
async def provision_users(
    body: ProvisionRequest, db: DbSession, settings: SettingsDep
) -> ProvisionResponse:
    """Create/activate users with a preset role. All-or-nothing; `dry_run` only validates."""
    return await ProvisioningService(db, settings).provision(body)

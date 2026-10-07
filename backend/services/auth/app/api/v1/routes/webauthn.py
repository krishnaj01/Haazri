from typing import Any

from fastapi import APIRouter

from app.core.deps import DbSession, WebAuthnSvc, permitted
from app.repositories.users import UserRepository
from app.schemas.device import CredentialOut
from app.schemas.webauthn import RegistrationVerifyRequest
from common.security.rbac import Permission

router = APIRouter(prefix="/webauthn", tags=["webauthn"])
Student = permitted(Permission.DEVICE_REGISTER_OWN)


@router.post("/register/options", summary="Start passkey registration for the attendance device")
async def register_options(user: Student, db: DbSession, svc: WebAuthnSvc) -> dict[str, Any]:
    return await svc.registration_options(await UserRepository(db).get_or_404(user.id))


@router.post("/register/verify", response_model=CredentialOut, status_code=201)
async def register_verify(
    body: RegistrationVerifyRequest, user: Student, db: DbSession, svc: WebAuthnSvc
) -> CredentialOut:
    student = await UserRepository(db).get_or_404(user.id)
    cred = await svc.verify_registration(student, body.credential, body.device_label)
    return CredentialOut.model_validate(cred)

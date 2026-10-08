import uuid

from fastapi import APIRouter, Depends, Query

from app.core.deps import Devices, permitted
from app.models import DeviceRequestStatus
from app.schemas.device import (
    ChangeRequestCreate,
    DeviceHistory,
    DeviceRequestOut,
    DeviceRequestWithStudent,
    MyDeviceRequest,
    MyDevices,
    OpenWindowRequest,
    RegistrationWindowOut,
    ReviewDecision,
    ReviewerOut,
    RevokeRequest,
)
from common.pagination import Page, PageParams, page_params
from common.schemas import Message
from common.security.rbac import Permission

router = APIRouter(prefix="/devices", tags=["devices"])
Owner = permitted(Permission.DEVICE_REGISTER_OWN)
Student = permitted(Permission.DEVICE_REQUEST_CHANGE)
Reviewer = permitted(Permission.DEVICE_REVIEW)
Revoker = permitted(Permission.DEVICE_REVOKE)


@router.get("/me", response_model=MyDevices, summary="My device, history and replacement status")
async def my_devices(user: Owner, svc: Devices) -> MyDevices:
    return await svc.my_devices(user.id)


@router.get(
    "/reviewers",
    response_model=list[ReviewerOut],
    summary="Professors and admins a device change request can be addressed to",
)
async def list_reviewers(_: Student, svc: Devices) -> list[ReviewerOut]:
    return await svc.reviewers()


@router.post("/change-request", response_model=MyDeviceRequest, status_code=201)
async def create_change_request(
    body: ChangeRequestCreate, user: Student, svc: Devices
) -> MyDeviceRequest:
    return await svc.with_reviewer(await svc.create_request(user, body.reason, body.reviewer_id))


@router.get("/change-requests", response_model=Page[DeviceRequestWithStudent])
async def list_change_requests(
    user: Reviewer,
    svc: Devices,
    status: DeviceRequestStatus | None = Query(default=None),
    params: PageParams = Depends(page_params),
) -> Page[DeviceRequestWithStudent]:
    items, total = await svc.list_requests(user, status, params)
    return Page.build(items, total, params)


@router.post("/change-requests/{request_id}/approve", response_model=DeviceRequestOut)
async def approve_change_request(
    request_id: uuid.UUID, body: ReviewDecision, user: Reviewer, svc: Devices
) -> DeviceRequestOut:
    return DeviceRequestOut.model_validate(await svc.approve(user, request_id, body.note))


@router.post("/change-requests/{request_id}/reject", response_model=DeviceRequestOut)
async def reject_change_request(
    request_id: uuid.UUID, body: ReviewDecision, user: Reviewer, svc: Devices
) -> DeviceRequestOut:
    return DeviceRequestOut.model_validate(await svc.reject(user, request_id, body.note))


@router.get("/students/{student_id}/history", response_model=DeviceHistory)
async def student_device_history(student_id: uuid.UUID, _: Reviewer, svc: Devices) -> DeviceHistory:
    return await svc.history(student_id)


@router.post("/{credential_id}/revoke", response_model=Message)
async def revoke_device(
    credential_id: uuid.UUID, body: RevokeRequest, user: Revoker, svc: Devices
) -> Message:
    await svc.revoke(user, credential_id, body.reason)
    return Message(message="Device revoked")


@router.post("/register-window", response_model=RegistrationWindowOut, status_code=201)
async def open_registration_window(
    body: OpenWindowRequest, user: Revoker, svc: Devices
) -> RegistrationWindowOut:
    window = await svc.open_window(user, body.student_id, body.hours, body.reason)
    return RegistrationWindowOut.model_validate(window)

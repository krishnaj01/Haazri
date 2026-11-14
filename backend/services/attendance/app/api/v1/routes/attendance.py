import uuid

from fastapi import APIRouter, Depends, Response

from app.core.deps import Manual, Reports, Scans
from app.models import AttendanceStatus
from app.schemas.attendance import (
    CourseSummary,
    ManualMarkRequest,
    ManualMarkResponse,
    MyAttendance,
    ScanOptionsRequest,
    ScanOptionsResponse,
    ScanVerifyRequest,
    ScanVerifyResponse,
    SessionAttendance,
)
from common.pagination import Page, PageParams, page_params
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/attendance", tags=["attendance"])
Marker = permitted(Permission.ATTENDANCE_MARK)
Own = permitted(Permission.ATTENDANCE_READ_OWN)
Roster = permitted(Permission.ATTENDANCE_READ_SESSION)
ManualMarker = permitted(Permission.ATTENDANCE_MARK_MANUAL)


@router.post(
    "/scan/options",
    response_model=ScanOptionsResponse,
    summary="Step 1: validate the scanned QR (at scan time) and get a WebAuthn challenge",
)
async def scan_options(body: ScanOptionsRequest, actor: Marker, svc: Scans) -> ScanOptionsResponse:
    return await svc.options(actor, body.qr_token, body.scanned_at)


@router.post(
    "/scan/verify",
    response_model=ScanVerifyResponse,
    summary="Step 2: verify the passkey assertion and record START/FINAL",
)
async def scan_verify(body: ScanVerifyRequest, actor: Marker, svc: Scans) -> ScanVerifyResponse:
    return await svc.verify(actor, body.session_id, body.phase, body.assertion, body.device_info)


@router.get("/me", response_model=Page[MyAttendance])
async def my_attendance(
    actor: Own,
    svc: Reports,
    offering_id: uuid.UUID | None = None,
    status: AttendanceStatus | None = None,
    params: PageParams = Depends(page_params),
) -> Page[MyAttendance]:
    items, total = await svc.my_history(actor, params, offering_id=offering_id, status=status)
    return Page.build(items, total, params)


@router.get("/me/summary", response_model=list[CourseSummary], summary="Attendance % per course")
async def my_summary(actor: Own, svc: Reports) -> list[CourseSummary]:
    return await svc.my_summary(actor)


@router.get("/sessions/{session_id}", response_model=SessionAttendance)
async def session_attendance(
    session_id: uuid.UUID, actor: Roster, svc: Reports
) -> SessionAttendance:
    return await svc.session_roster(actor, session_id)


@router.get(
    "/sessions/{session_id}/export.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
async def export_csv(session_id: uuid.UUID, actor: Roster, svc: Reports) -> Response:
    body, filename = await svc.session_csv(actor, session_id)
    return Response(
        body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/sessions/{session_id}/manual",
    response_model=ManualMarkResponse,
    summary="Professor: mark students present (CONFIRMED) by roll number, any lecture state",
)
async def manual_mark(
    session_id: uuid.UUID, body: ManualMarkRequest, actor: ManualMarker, svc: Manual
) -> ManualMarkResponse:
    return await svc.mark(actor, session_id, body.roll_nos)

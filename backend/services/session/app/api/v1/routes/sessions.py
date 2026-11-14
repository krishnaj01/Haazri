import uuid

from fastapi import APIRouter, Depends, Query

from app.core.deps import Sessions
from app.models import SessionStatus
from app.schemas.session import QROut, SessionCreate, SessionEnd, SessionOut, WSTicket
from app.services.session_service import session_out
from common.pagination import Page, PageParams, page_params
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/sessions", tags=["sessions"])
Creator = permitted(Permission.SESSION_CREATE)
Manager = permitted(Permission.SESSION_MANAGE_OWN)
Viewer = permitted(Permission.SESSION_READ_LIVE)
AllReader = permitted(Permission.SESSION_MANAGE_OWN)


@router.post("", response_model=SessionOut, status_code=201)
async def create_session(body: SessionCreate, actor: Creator, svc: Sessions) -> SessionOut:
    return session_out(await svc.create(actor, body.offering_id, open_to_all=body.open_to_all))


@router.get("/live", response_model=Page[SessionOut], summary="Lectures currently accepting scans")
async def live_sessions(
    actor: Viewer, svc: Sessions, params: PageParams = Depends(page_params)
) -> Page[SessionOut]:
    rows, total = await svc.live(actor, params)
    return Page.build([session_out(s) for s in rows], total, params)


@router.get("", response_model=Page[SessionOut], summary="Professor: own lectures. Admin: all.")
async def list_sessions(
    actor: AllReader,
    svc: Sessions,
    status: list[SessionStatus] | None = Query(default=None),
    offering_id: uuid.UUID | None = None,
    params: PageParams = Depends(page_params),
) -> Page[SessionOut]:
    rows, total = await svc.list_visible(actor, params, statuses=status, offering_id=offering_id)
    return Page.build([session_out(s) for s in rows], total, params)


@router.get("/{session_id}", response_model=SessionOut)
async def get_session(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> SessionOut:
    return session_out(await svc.owned(actor, session_id))


@router.post("/{session_id}/start", response_model=SessionOut)
async def start_session(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> SessionOut:
    return session_out(await svc.start(actor, session_id))


@router.post(
    "/{session_id}/end", response_model=SessionOut, summary="Open the final verification window"
)
async def end_session(
    session_id: uuid.UUID, actor: Manager, svc: Sessions, body: SessionEnd | None = None
) -> SessionOut:
    window = body.final_window_seconds if body else None
    return session_out(await svc.end(actor, session_id, window))


@router.post(
    "/{session_id}/stop-check-in",
    response_model=SessionOut,
    summary="Hide the check-in QR now (before the check-in window runs out)",
)
async def stop_check_in(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> SessionOut:
    return session_out(await svc.stop_check_in(actor, session_id))


@router.post(
    "/{session_id}/reopen-check-in",
    response_model=SessionOut,
    summary="Show the check-in QR again for another check-in window",
)
async def reopen_check_in(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> SessionOut:
    return session_out(await svc.reopen_check_in(actor, session_id))


@router.post("/{session_id}/close", response_model=SessionOut)
async def close_session(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> SessionOut:
    return session_out(await svc.close(actor, session_id))


@router.get(
    "/{session_id}/qr",
    response_model=QROut,
    summary="Current QR (fallback when the WebSocket drops)",
)
async def current_qr(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> QROut:
    return svc.current_qr(await svc.owned(actor, session_id))


@router.post("/{session_id}/ws-ticket", response_model=WSTicket, status_code=201)
async def ws_ticket(session_id: uuid.UUID, actor: Manager, svc: Sessions) -> WSTicket:
    return await svc.issue_ws_ticket(actor, session_id)

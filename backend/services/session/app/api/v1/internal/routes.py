import uuid

from fastapi import APIRouter, Depends

from app.core.deps import DbSession, Sessions
from app.repositories.sessions import SessionRepository
from app.schemas.session import (
    CourseStats,
    CourseStatsRequest,
    QRValidateRequest,
    QRValidateResponse,
    SessionLookupRequest,
    SessionOut,
)
from app.services.session_service import session_out
from common.internal import require_internal

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal)])


@router.post("/qr/validate", response_model=QRValidateResponse)
async def validate_qr(body: QRValidateRequest, svc: Sessions) -> QRValidateResponse:
    return await svc.validate_scan(body.token, body.student_id, body.scanned_at, body.received_at)


@router.get("/sessions/{session_id}", response_model=SessionOut)
async def get_session(session_id: uuid.UUID, db: DbSession) -> SessionOut:
    return session_out(await SessionRepository(db).get_or_404(session_id))


@router.post("/sessions/lookup", response_model=list[SessionOut])
async def lookup_sessions(body: SessionLookupRequest, db: DbSession) -> list[SessionOut]:
    return [session_out(s) for s in await SessionRepository(db).many(body.ids)]


@router.post("/courses/stats", response_model=list[CourseStats])
async def course_stats(body: CourseStatsRequest, db: DbSession) -> list[CourseStats]:
    rows = await SessionRepository(db).course_stats(body.course_ids)
    return [
        CourseStats(course_id=c.id, code=c.code, name=c.name, semester=c.semester, lectures_held=n)
        for c, n in rows
    ]

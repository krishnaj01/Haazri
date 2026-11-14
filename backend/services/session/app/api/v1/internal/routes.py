import uuid

from fastapi import APIRouter, Depends

from app.core.deps import DbSession, Sessions
from app.repositories.sessions import SessionRepository
from app.schemas.session import (
    HeldLecture,
    HeldLectureQuery,
    LectureCount,
    OfferingStats,
    OfferingStatsRequest,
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


@router.post("/offerings/stats", response_model=list[OfferingStats])
async def offering_stats(body: OfferingStatsRequest, db: DbSession) -> list[OfferingStats]:
    held = await SessionRepository(db).lectures_held(body.offering_ids)
    return [OfferingStats(offering_id=o, lectures_held=held.get(o, 0)) for o in body.offering_ids]


@router.post("/lectures/held", response_model=list[HeldLecture])
async def held_lectures(body: HeldLectureQuery, db: DbSession) -> list[HeldLecture]:
    rows = await SessionRepository(db).held(
        offering_ids=body.offering_ids, professor_id=body.professor_id, since=body.since
    )
    return [HeldLecture.model_validate(r) for r in rows]


@router.get("/offerings/{offering_id}/lecture-count", response_model=LectureCount)
async def lecture_count(offering_id: uuid.UUID, db: DbSession) -> LectureCount:
    return LectureCount(count=await SessionRepository(db).count_for_offering(offering_id))

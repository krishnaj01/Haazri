import uuid

from fastapi import APIRouter, Depends

from app.core.deps import DbSession, RedisClient
from app.repositories.attendance import AttendanceRepository
from app.schemas.attendance import Counts
from app.services.report_service import expire_session
from common.internal import require_internal

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal)])


@router.post(
    "/sessions/{session_id}/expire", summary="TEMPORARY -> EXPIRED after the lecture closes"
)
async def expire(session_id: uuid.UUID, db: DbSession, redis: RedisClient) -> dict[str, int]:
    return {"expired": await expire_session(db, redis, session_id)}


@router.get("/sessions/{session_id}/counts", response_model=Counts)
async def counts(session_id: uuid.UUID, db: DbSession) -> Counts:
    return await AttendanceRepository(db).counts(session_id)

"""Dashboard aggregates: students see their own weeks, professors their lectures, admins all."""

import uuid

from fastapi import APIRouter, Query

from app.core.deps import Stats
from app.schemas.stats import MyStats, OfferingStats, Overview
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/attendance", tags=["attendance stats"])
Own = permitted(Permission.ATTENDANCE_READ_OWN)
Reporter = permitted(Permission.ATTENDANCE_READ_SESSION)


@router.get("/me/stats", response_model=MyStats, summary="My attendance per week")
async def my_stats(actor: Own, svc: Stats, weeks: int = Query(default=12, ge=1, le=52)) -> MyStats:
    return await svc.my_stats(actor, weeks)


@router.get(
    "/stats/overview",
    response_model=Overview,
    summary="Rates, daily lectures, at-risk students (professor: own lectures; admin: all)",
)
async def overview(
    actor: Reporter, svc: Stats, days: int = Query(default=90, ge=7, le=365)
) -> Overview:
    return await svc.overview(actor, days)


@router.get(
    "/stats/offerings/{offering_id}",
    response_model=OfferingStats,
    summary="Per-lecture and per-student attendance for one course offering",
)
async def offering_stats(offering_id: uuid.UUID, actor: Reporter, svc: Stats) -> OfferingStats:
    return await svc.offering(actor, offering_id)

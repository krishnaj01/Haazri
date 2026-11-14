"""Service-to-service endpoints (session, attendance). Require X-Internal-Token."""

import uuid

from fastapi import APIRouter, Depends

from app.core.deps import DbSession
from app.repositories.academic import EnrollmentRepository, OfferingRepository, ProfileRepository
from app.schemas.offering import (
    EnrollmentCheck,
    EnrollmentCheckResult,
    OfferingBrief,
    OfferingLookupRequest,
    RollLookupRequest,
    RollLookupResult,
    Roster,
    StudentByRoll,
    StudentOfferings,
)
from app.services.offering_service import brief
from common.internal import require_internal
from common.security.rbac import Role

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(require_internal)])


@router.get("/offerings/{offering_id}", response_model=OfferingBrief)
async def get_offering(offering_id: uuid.UUID, db: DbSession) -> OfferingBrief:
    return brief(await OfferingRepository(db).get_or_404(offering_id))


@router.post("/offerings/lookup", response_model=list[OfferingBrief])
async def lookup_offerings(body: OfferingLookupRequest, db: DbSession) -> list[OfferingBrief]:
    return [brief(o) for o in await OfferingRepository(db).many(body.ids)]


@router.get("/offerings/{offering_id}/roster", response_model=Roster)
async def roster(offering_id: uuid.UUID, db: DbSession) -> Roster:
    return Roster(student_ids=await EnrollmentRepository(db).roster(offering_id))


@router.post("/enrollments/check", response_model=EnrollmentCheckResult)
async def check_enrollment(body: EnrollmentCheck, db: DbSession) -> EnrollmentCheckResult:
    row = await EnrollmentRepository(db).get_pair(body.offering_id, body.student_id)
    return EnrollmentCheckResult(enrolled=row is not None)


@router.get("/students/{student_id}/offerings", response_model=StudentOfferings)
async def student_offerings(student_id: uuid.UUID, db: DbSession) -> StudentOfferings:
    return StudentOfferings(
        offering_ids=await EnrollmentRepository(db).offering_ids_for(student_id)
    )


@router.post("/students/by-roll", response_model=RollLookupResult)
async def students_by_roll(body: RollLookupRequest, db: DbSession) -> RollLookupResult:
    """Student accounts for roll numbers (trimmed, case-insensitive); unknown ones are omitted."""
    found = await ProfileRepository(db).by_roll_nos_ci(body.roll_nos)
    return RollLookupResult(
        students=[
            StudentByRoll(roll_no=roll, student_id=p.user_id)
            for roll, p in sorted(found.items())
            if p.role == Role.STUDENT
        ]
    )

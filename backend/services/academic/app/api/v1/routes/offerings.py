"""Course offerings, professor mapping and enrollments.

Read offerings (`course:read`) is role-scoped: admin = all, professor = the ones they teach,
student = the ones they are enrolled in (others get 404). Rosters need `enrollment:read`
(professors: own offerings only). Mutations: `course:manage` / `enrollment:manage` (admin).
"""

import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.core.deps import Offerings
from app.schemas.offering import (
    EnrollmentOut,
    EnrollRequest,
    EnrollResult,
    OfferingCreate,
    OfferingOut,
    OfferingProfessorsSet,
    OfferingUpdate,
)
from common.pagination import Page, PageParams, page_params
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/academic/offerings", tags=["course offerings"])
Reader = permitted(Permission.COURSE_READ)
Manager = permitted(Permission.COURSE_MANAGE)
RosterReader = permitted(Permission.ENROLLMENT_READ)
EnrollManager = permitted(Permission.ENROLLMENT_MANAGE)


@router.get("", response_model=Page[OfferingOut])
async def list_offerings(
    actor: Reader,
    svc: Offerings,
    q: str | None = Query(default=None, max_length=100),
    semester_id: uuid.UUID | None = None,
    course_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    professor_id: uuid.UUID | None = None,
    active: bool | None = None,
    current: bool = Query(default=False, description="Only the current semester"),
    params: PageParams = Depends(page_params),
) -> Page[OfferingOut]:
    rows, total = await svc.list_visible(
        actor,
        params,
        q=q,
        semester_id=semester_id,
        course_id=course_id,
        department_id=department_id,
        professor_id=professor_id,
        active=active,
        current_only=current,
    )
    return Page.build(await svc.to_out(rows), total, params)


@router.post("", response_model=OfferingOut, status_code=201)
async def create_offering(body: OfferingCreate, actor: Manager, svc: Offerings) -> OfferingOut:
    return (await svc.to_out([await svc.create(actor, body)]))[0]


@router.get("/{offering_id}", response_model=OfferingOut)
async def get_offering(offering_id: uuid.UUID, actor: Reader, svc: Offerings) -> OfferingOut:
    return (await svc.to_out([await svc.get_visible(actor, offering_id)]))[0]


@router.patch("/{offering_id}", response_model=OfferingOut)
async def update_offering(
    offering_id: uuid.UUID, body: OfferingUpdate, actor: Manager, svc: Offerings
) -> OfferingOut:
    return (await svc.to_out([await svc.update(actor, offering_id, body)]))[0]


@router.put("/{offering_id}/professors", response_model=OfferingOut)
async def set_offering_professors(
    offering_id: uuid.UUID, body: OfferingProfessorsSet, actor: Manager, svc: Offerings
) -> OfferingOut:
    return (await svc.to_out([await svc.set_professors(actor, offering_id, body)]))[0]


@router.delete("/{offering_id}", status_code=204)
async def delete_offering(offering_id: uuid.UUID, actor: Manager, svc: Offerings) -> Response:
    await svc.delete(actor, offering_id)
    return Response(status_code=204)


@router.get("/{offering_id}/enrollments", response_model=Page[EnrollmentOut])
async def list_enrollments(
    offering_id: uuid.UUID,
    actor: RosterReader,
    svc: Offerings,
    params: PageParams = Depends(page_params),
) -> Page[EnrollmentOut]:
    items, total = await svc.roster_page(actor, offering_id, params)
    return Page.build(items, total, params)


@router.post("/{offering_id}/enrollments", response_model=EnrollResult)
async def enroll_students(
    offering_id: uuid.UUID, body: EnrollRequest, actor: EnrollManager, svc: Offerings
) -> EnrollResult:
    return await svc.enroll(actor, offering_id, body.student_ids)


@router.delete("/{offering_id}/enrollments/{student_id}", status_code=204)
async def unenroll_student(
    offering_id: uuid.UUID, student_id: uuid.UUID, actor: EnrollManager, svc: Offerings
) -> Response:
    await svc.unenroll(actor, offering_id, student_id)
    return Response(status_code=204)

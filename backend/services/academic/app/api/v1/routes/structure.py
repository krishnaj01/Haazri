"""Departments, semesters and the course catalog.

Read: any active user (`course:read`). Write: admins (`course:manage`).
"""

import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.core.deps import Structure
from app.schemas.structure import (
    CourseCreate,
    CourseOut,
    CourseUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    SemesterCreate,
    SemesterOut,
    SemesterUpdate,
)
from common.pagination import Page, PageParams, page_params
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/academic", tags=["academic structure"])
Reader = permitted(Permission.COURSE_READ)
Manager = permitted(Permission.COURSE_MANAGE)
Q = Query(default=None, max_length=100)


# ---- departments ----------------------------------------------------------------------
@router.get("/departments", response_model=Page[DepartmentOut])
async def list_departments(
    _: Reader, svc: Structure, q: str | None = Q, params: PageParams = Depends(page_params)
) -> Page[DepartmentOut]:
    rows, total = await svc.departments.page(svc.departments.search(q), params)
    return Page.build([DepartmentOut.model_validate(r) for r in rows], total, params)


@router.post("/departments", response_model=DepartmentOut, status_code=201)
async def create_department(
    body: DepartmentCreate, actor: Manager, svc: Structure
) -> DepartmentOut:
    return DepartmentOut.model_validate(await svc.create_department(actor, body))


@router.patch("/departments/{dept_id}", response_model=DepartmentOut)
async def update_department(
    dept_id: uuid.UUID, body: DepartmentUpdate, actor: Manager, svc: Structure
) -> DepartmentOut:
    return DepartmentOut.model_validate(await svc.update_department(actor, dept_id, body))


@router.delete("/departments/{dept_id}", status_code=204)
async def delete_department(dept_id: uuid.UUID, actor: Manager, svc: Structure) -> Response:
    await svc.delete_department(actor, dept_id)
    return Response(status_code=204)


# ---- semesters ------------------------------------------------------------------------
@router.get("/semesters", response_model=Page[SemesterOut])
async def list_semesters(
    _: Reader, svc: Structure, q: str | None = Q, params: PageParams = Depends(page_params)
) -> Page[SemesterOut]:
    rows, total = await svc.semesters.page(svc.semesters.search(q), params)
    return Page.build([SemesterOut.model_validate(r) for r in rows], total, params)


@router.post("/semesters", response_model=SemesterOut, status_code=201)
async def create_semester(body: SemesterCreate, actor: Manager, svc: Structure) -> SemesterOut:
    return SemesterOut.model_validate(await svc.create_semester(actor, body))


@router.patch("/semesters/{sem_id}", response_model=SemesterOut)
async def update_semester(
    sem_id: uuid.UUID, body: SemesterUpdate, actor: Manager, svc: Structure
) -> SemesterOut:
    return SemesterOut.model_validate(await svc.update_semester(actor, sem_id, body))


@router.post("/semesters/{sem_id}/make-current", response_model=SemesterOut)
async def make_current_semester(sem_id: uuid.UUID, actor: Manager, svc: Structure) -> SemesterOut:
    return SemesterOut.model_validate(await svc.make_current(actor, sem_id))


@router.delete("/semesters/{sem_id}", status_code=204)
async def delete_semester(sem_id: uuid.UUID, actor: Manager, svc: Structure) -> Response:
    await svc.delete_semester(actor, sem_id)
    return Response(status_code=204)


# ---- course catalog -------------------------------------------------------------------
@router.get("/courses", response_model=Page[CourseOut])
async def list_courses(
    _: Reader,
    svc: Structure,
    q: str | None = Q,
    department_id: uuid.UUID | None = None,
    active: bool | None = None,
    params: PageParams = Depends(page_params),
) -> Page[CourseOut]:
    stmt = svc.courses.search(q=q, department_id=department_id, active=active)
    rows, total = await svc.courses.page(stmt, params)
    return Page.build(await svc.course_out(rows), total, params)


@router.post("/courses", response_model=CourseOut, status_code=201)
async def create_course(body: CourseCreate, actor: Manager, svc: Structure) -> CourseOut:
    return (await svc.course_out([await svc.create_course(actor, body)]))[0]


@router.get("/courses/{course_id}", response_model=CourseOut)
async def get_course(course_id: uuid.UUID, _: Reader, svc: Structure) -> CourseOut:
    return (await svc.course_out([await svc.courses.get_or_404(course_id)]))[0]


@router.patch("/courses/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: uuid.UUID, body: CourseUpdate, actor: Manager, svc: Structure
) -> CourseOut:
    return (await svc.course_out([await svc.update_course(actor, course_id, body)]))[0]


@router.delete("/courses/{course_id}", status_code=204)
async def delete_course(course_id: uuid.UUID, actor: Manager, svc: Structure) -> Response:
    await svc.delete_course(actor, course_id)
    return Response(status_code=204)

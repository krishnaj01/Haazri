import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.core.deps import Courses
from app.schemas.course import CourseCreate, CourseOut, CourseUpdate
from common.pagination import Page, PageParams, page_params
from common.security.deps import permitted
from common.security.rbac import Permission

router = APIRouter(prefix="/courses", tags=["courses"])
Reader = permitted(Permission.COURSE_READ)
Manager = permitted(Permission.COURSE_MANAGE)


@router.post("", response_model=CourseOut, status_code=201)
async def create_course(body: CourseCreate, actor: Manager, svc: Courses) -> CourseOut:
    return (await svc.to_out([await svc.create(actor, body)]))[0]


@router.get(
    "",
    response_model=Page[CourseOut],
    summary="Role-scoped: admin=all, professor=own, student=active",
)
async def list_courses(
    actor: Reader,
    svc: Courses,
    q: str | None = Query(default=None, max_length=100),
    semester: str | None = None,
    professor_id: uuid.UUID | None = None,
    active: bool | None = None,
    params: PageParams = Depends(page_params),
) -> Page[CourseOut]:
    rows, total = await svc.list_visible(
        actor, params, q=q, semester=semester, professor_id=professor_id, active=active
    )
    return Page.build(await svc.to_out(rows), total, params)


@router.get("/{course_id}", response_model=CourseOut)
async def get_course(course_id: uuid.UUID, actor: Reader, svc: Courses) -> CourseOut:
    return (await svc.to_out([await svc.get_visible(actor, course_id)]))[0]


@router.patch("/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: uuid.UUID, body: CourseUpdate, actor: Manager, svc: Courses
) -> CourseOut:
    return (await svc.to_out([await svc.update(actor, course_id, body)]))[0]


@router.delete("/{course_id}", status_code=204)
async def delete_course(course_id: uuid.UUID, actor: Manager, svc: Courses) -> Response:
    await svc.delete(actor, course_id)
    return Response(status_code=204)

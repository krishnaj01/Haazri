"""Academic profiles. List/read: `profile:read` (admins); edit: `profile:manage` (admins).
`/academic/me` is open to every active user and returns only their own data."""

import uuid

from fastapi import APIRouter, Depends, Query

from app.core.deps import Offerings, Profiles
from app.models import Program
from app.schemas.profile import MyAcademics, ProfileOut, ProfileUpsert
from common.pagination import Page, PageParams, page_params
from common.security.deps import CurrentUser, permitted, require_active
from common.security.rbac import Permission, Role

router = APIRouter(prefix="/academic", tags=["academic profiles"])
Reader = permitted(Permission.PROFILE_READ)
Manager = permitted(Permission.PROFILE_MANAGE)


@router.get("/me", response_model=MyAcademics, summary="My profile and my course offerings")
async def my_academics(
    svc: Profiles, offerings: Offerings, actor: CurrentUser = Depends(require_active)
) -> MyAcademics:
    return await svc.mine(actor, offerings)


@router.get("/profiles", response_model=Page[ProfileOut])
async def list_profiles(
    _: Reader,
    svc: Profiles,
    role: Role | None = None,
    department_id: uuid.UUID | None = None,
    program: Program | None = None,
    batch_year: int | None = Query(default=None, ge=1990, le=2100),
    q: str | None = Query(default=None, max_length=100),
    params: PageParams = Depends(page_params),
) -> Page[ProfileOut]:
    rows, total = await svc.list(
        params, role=role, department_id=department_id, program=program, batch_year=batch_year, q=q
    )
    return Page.build([ProfileOut.model_validate(r) for r in rows], total, params)


@router.get("/profiles/{user_id}", response_model=ProfileOut)
async def get_profile(user_id: uuid.UUID, _: Reader, svc: Profiles) -> ProfileOut:
    return ProfileOut.model_validate(await svc.get(user_id))


@router.put("/profiles/{user_id}", response_model=ProfileOut)
async def upsert_profile(
    user_id: uuid.UUID, body: ProfileUpsert, actor: Manager, svc: Profiles
) -> ProfileOut:
    return ProfileOut.model_validate(await svc.upsert(actor, user_id, body))

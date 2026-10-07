import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.core.deps import DbSession, UserAdmin, permitted
from app.repositories.audit import audit_query
from app.repositories.users import UserRepository
from app.schemas.admin import AdminStats, AuditEventOut, StatusChange
from app.schemas.user import UserDetail
from common.pagination import Page, PageParams, page_params, paginate
from common.security.rbac import Permission, Role, UserStatus

router = APIRouter(prefix="/admin", tags=["admin"])
Approver = permitted(Permission.USER_APPROVE)
Manager = permitted(Permission.USER_MANAGE)
Reader = permitted(Permission.USER_READ)
Auditor = permitted(Permission.AUDIT_READ)


@router.get("/users", response_model=Page[UserDetail])
async def list_users(
    _: Reader,
    db: DbSession,
    role: Role | None = None,
    status: UserStatus | None = None,
    q: str | None = Query(default=None, max_length=100),
    params: PageParams = Depends(page_params),
) -> Page[UserDetail]:
    repo = UserRepository(db)
    rows, total = await repo.page(repo.search(role=role, status=status, q=q), params)
    return Page.build([UserDetail.model_validate(u) for u in rows], total, params)


@router.get("/users/{user_id}", response_model=UserDetail)
async def get_user(user_id: uuid.UUID, _: Reader, db: DbSession) -> UserDetail:
    return UserDetail.model_validate(await UserRepository(db).get_or_404(user_id))


@router.post("/users/{user_id}/approve", response_model=UserDetail)
async def approve_user(user_id: uuid.UUID, actor: Approver, svc: UserAdmin) -> UserDetail:
    return UserDetail.model_validate(await svc.approve(actor, user_id))


@router.post("/users/{user_id}/reject", response_model=UserDetail)
async def reject_user(
    user_id: uuid.UUID, body: StatusChange, actor: Approver, svc: UserAdmin
) -> UserDetail:
    return UserDetail.model_validate(await svc.reject(actor, user_id, body.reason))


@router.post("/users/{user_id}/suspend", response_model=UserDetail)
async def suspend_user(
    user_id: uuid.UUID, body: StatusChange, actor: Manager, svc: UserAdmin
) -> UserDetail:
    return UserDetail.model_validate(await svc.suspend(actor, user_id, body.reason))


@router.post("/users/{user_id}/reactivate", response_model=UserDetail)
async def reactivate_user(user_id: uuid.UUID, actor: Manager, svc: UserAdmin) -> UserDetail:
    return UserDetail.model_validate(await svc.reactivate(actor, user_id))


@router.get("/stats", response_model=AdminStats)
async def admin_stats(_: Manager, svc: UserAdmin) -> AdminStats:
    return await svc.stats()


@router.get("/audit", response_model=Page[AuditEventOut])
async def audit_log(
    _: Auditor,
    db: DbSession,
    event_type: str | None = None,
    actor_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    entity_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    params: PageParams = Depends(page_params),
) -> Page[AuditEventOut]:
    stmt = audit_query(
        event_type=event_type,
        actor_id=actor_id,
        session_id=session_id,
        entity_id=entity_id,
        since=since,
        until=until,
    )
    rows, total = await paginate(db, stmt, params)
    return Page.build([AuditEventOut.model_validate(r) for r in rows], total, params)

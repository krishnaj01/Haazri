import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from common.audit import AuditEvent


def audit_query(
    *,
    event_type: str | None = None,
    actor_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    entity_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> Select[Any]:
    stmt = select(AuditEvent).order_by(AuditEvent.ts.desc())
    if event_type:
        stmt = stmt.where(AuditEvent.event_type == event_type)
    if actor_id:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if session_id:
        stmt = stmt.where(AuditEvent.session_id == session_id)
    if entity_id:
        stmt = stmt.where(AuditEvent.entity_id == entity_id)
    if since:
        stmt = stmt.where(AuditEvent.ts >= since)
    if until:
        stmt = stmt.where(AuditEvent.ts <= until)
    return stmt


async def counts_by_event(db: AsyncSession, since: datetime) -> list[tuple[str, int]]:
    n = func.count().label("n")
    rows = await db.execute(
        select(AuditEvent.event_type, n)
        .where(AuditEvent.ts >= since)
        .group_by(AuditEvent.event_type)
        .order_by(n.desc(), AuditEvent.event_type)
    )
    return [(t, int(c)) for t, c in rows.all()]


async def scan_rejections(
    db: AsyncSession, since: datetime, tz: str
) -> tuple[list[tuple[str, int]], dict[date, int]]:
    """SCAN_REJECTED since `since`: per error code, and per local day."""
    base = (AuditEvent.event_type == "SCAN_REJECTED", AuditEvent.ts >= since)
    code = func.coalesce(AuditEvent.meta["code"].astext, "unknown").label("code")
    n = func.count().label("n")
    by_code = await db.execute(select(code, n).where(*base).group_by(code).order_by(n.desc(), code))
    day = func.date(func.timezone(tz, AuditEvent.ts)).label("day")
    by_day = await db.execute(select(day, func.count()).where(*base).group_by(day))
    return [(c, int(k)) for c, k in by_code.all()], {d: int(k) for d, k in by_day.all()}

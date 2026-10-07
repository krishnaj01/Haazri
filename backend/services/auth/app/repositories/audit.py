import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Select, select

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

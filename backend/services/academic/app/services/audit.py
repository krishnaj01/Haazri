from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from common.audit import AuditEventType, write_audit
from common.security.deps import CurrentUser

SERVICE = "academic"


def audit(
    db: AsyncSession,
    actor: CurrentUser,
    event: AuditEventType,
    entity_type: str,
    entity_id: Any,
    **meta: Any,
) -> None:
    write_audit(
        db,
        event,
        service=SERVICE,
        actor_id=actor.id,
        actor_role=actor.role,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata={k: v for k, v in meta.items() if v is not None},
    )

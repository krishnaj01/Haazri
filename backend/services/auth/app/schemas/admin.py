import uuid
from datetime import date, datetime
from typing import Any

from pydantic import Field

from common.schemas import APIModel


class StatusChange(APIModel):
    reason: str | None = Field(default=None, max_length=500)


class AdminStats(APIModel):
    users_by_role: dict[str, int]
    pending_professors: int
    pending_device_requests: int
    suspended_users: int


class CountItem(APIModel):
    key: str
    count: int


class DailyRejections(APIModel):
    date: date
    count: int


class AuditSummary(APIModel):
    days: int
    by_event: list[CountItem]  # most frequent first
    scan_rejections: list[CountItem]  # SCAN_REJECTED by error code, most frequent first
    daily_rejections: list[DailyRejections]  # one point per day, zeros included


class AuditEventOut(APIModel):
    id: uuid.UUID
    ts: datetime
    service: str
    event_type: str
    actor_id: uuid.UUID | None
    actor_role: str | None
    entity_type: str | None
    entity_id: str | None
    session_id: uuid.UUID | None
    ip: str | None
    request_id: str | None
    meta: dict[str, Any] = Field(serialization_alias="metadata")


class UserLookupRequest(APIModel):
    ids: list[uuid.UUID] = Field(max_length=500)

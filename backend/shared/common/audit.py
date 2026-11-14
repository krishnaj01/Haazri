"""Append-only, cross-service audit trail stored in the `audit` schema.

Every mutation writes its audit row in the *same transaction* as the change itself,
so an audit record exists if and only if the change committed.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from common.context import client_ip_ctx, request_id_ctx
from common.db import make_base

AUDIT_SCHEMA = "audit"
AuditBase = make_base(AUDIT_SCHEMA)


class AuditEventType(StrEnum):
    # auth / users
    USER_LOGGED_IN = "USER_LOGGED_IN"
    LOGIN_DENIED_DOMAIN = "LOGIN_DENIED_DOMAIN"
    USER_REGISTERED = "USER_REGISTERED"
    PROFESSOR_APPROVED = "PROFESSOR_APPROVED"
    PROFESSOR_REJECTED = "PROFESSOR_REJECTED"
    USER_SUSPENDED = "USER_SUSPENDED"
    USER_REACTIVATED = "USER_REACTIVATED"
    REFRESH_TOKEN_REUSE = "REFRESH_TOKEN_REUSE"  # noqa: S105
    USER_PROVISIONED = "USER_PROVISIONED"  # created/role-set by an admin upload
    # devices
    DEVICE_REGISTERED = "DEVICE_REGISTERED"
    DEVICE_CHANGE_REQUESTED = "DEVICE_CHANGE_REQUESTED"
    DEVICE_CHANGE_APPROVED = "DEVICE_CHANGE_APPROVED"
    DEVICE_CHANGE_REJECTED = "DEVICE_CHANGE_REJECTED"
    DEVICE_REVOKED = "DEVICE_REVOKED"
    REGISTRATION_WINDOW_OPENED = "REGISTRATION_WINDOW_OPENED"
    CLONE_SUSPECTED = "CLONE_SUSPECTED"
    # courses / sessions
    COURSE_CREATED = "COURSE_CREATED"
    COURSE_UPDATED = "COURSE_UPDATED"
    COURSE_DELETED = "COURSE_DELETED"
    # academic structure
    DEPARTMENT_CREATED = "DEPARTMENT_CREATED"
    DEPARTMENT_UPDATED = "DEPARTMENT_UPDATED"
    DEPARTMENT_DELETED = "DEPARTMENT_DELETED"
    SEMESTER_CREATED = "SEMESTER_CREATED"
    SEMESTER_UPDATED = "SEMESTER_UPDATED"
    SEMESTER_DELETED = "SEMESTER_DELETED"
    OFFERING_CREATED = "OFFERING_CREATED"
    OFFERING_UPDATED = "OFFERING_UPDATED"
    OFFERING_DELETED = "OFFERING_DELETED"
    OFFERING_PROFESSORS_SET = "OFFERING_PROFESSORS_SET"
    ENROLLMENT_ADDED = "ENROLLMENT_ADDED"
    ENROLLMENT_REMOVED = "ENROLLMENT_REMOVED"
    PROFILE_UPDATED = "PROFILE_UPDATED"
    BULK_IMPORT_COMMITTED = "BULK_IMPORT_COMMITTED"
    SESSION_CREATED = "SESSION_CREATED"
    SESSION_STARTED = "SESSION_STARTED"
    CHECK_IN_REOPENED = "CHECK_IN_REOPENED"
    CHECK_IN_STOPPED = "CHECK_IN_STOPPED"
    FINAL_VERIFICATION_STARTED = "FINAL_VERIFICATION_STARTED"
    SESSION_CLOSED = "SESSION_CLOSED"
    # attendance
    START_ATTENDANCE_ACCEPTED = "START_ATTENDANCE_ACCEPTED"
    ATTENDANCE_CONFIRMED = "ATTENDANCE_CONFIRMED"
    ATTENDANCE_EXPIRED = "ATTENDANCE_EXPIRED"
    ATTENDANCE_MARKED_MANUALLY = "ATTENDANCE_MARKED_MANUALLY"
    SCAN_REJECTED = "SCAN_REJECTED"


class AuditEvent(AuditBase):  # type: ignore[valid-type,misc]
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_audit_events_ts", "ts"),
        Index("ix_audit_events_event_type", "event_type"),
        Index("ix_audit_events_actor_id", "actor_id"),
        Index("ix_audit_events_session_id", "session_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    service: Mapped[str] = mapped_column(String(32))
    event_type: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor_role: Mapped[str | None] = mapped_column(String(16))
    entity_type: Mapped[str | None] = mapped_column(String(32))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    session_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    ip: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict)


def write_audit(
    db: AsyncSession,
    event_type: AuditEventType,
    *,
    service: str,
    actor_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    entity_type: str | None = None,
    entity_id: Any = None,
    session_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    """Stage an audit row on `db`. The caller's commit persists it atomically."""
    event = AuditEvent(
        service=service,
        event_type=event_type.value,
        actor_id=actor_id,
        actor_role=actor_role,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        session_id=session_id,
        ip=client_ip_ctx.get(),
        request_id=request_id_ctx.get(),
        meta=metadata or {},
    )
    db.add(event)
    return event

"""Typed wrappers over other services' /internal APIs."""

import uuid
from typing import Any, Protocol

from common.internal import InternalClient


class AcademicDirectory(Protocol):
    async def get_offering(self, offering_id: uuid.UUID) -> dict[str, Any]: ...

    async def is_enrolled(self, offering_id: uuid.UUID, student_id: uuid.UUID) -> bool: ...

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]: ...


class AttendanceGateway(Protocol):
    async def expire_session(self, session_id: uuid.UUID) -> dict[str, Any]: ...

    async def counts(self, session_id: uuid.UUID) -> dict[str, int]: ...


class AcademicClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def get_offering(self, offering_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.get(f"/internal/offerings/{offering_id}")  # type: ignore[no-any-return]

    async def is_enrolled(self, offering_id: uuid.UUID, student_id: uuid.UUID) -> bool:
        body = await self._c.post(
            "/internal/enrollments/check",
            json={"offering_id": str(offering_id), "student_id": str(student_id)},
        )
        return bool(body["enrolled"])

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        body = await self._c.get(f"/internal/students/{student_id}/offerings")
        return [uuid.UUID(i) for i in body["offering_ids"]]


class AttendanceClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def expire_session(self, session_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.post(f"/internal/sessions/{session_id}/expire")  # type: ignore[no-any-return]

    async def counts(self, session_id: uuid.UUID) -> dict[str, int]:
        return await self._c.get(f"/internal/sessions/{session_id}/counts")  # type: ignore[no-any-return]

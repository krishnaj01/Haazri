"""Typed wrappers over other services' /internal APIs."""

import uuid
from typing import Any, Protocol

from common.internal import InternalClient


class AuthDirectory(Protocol):
    async def get_user(self, user_id: uuid.UUID) -> dict[str, Any]: ...

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]: ...


class AttendanceGateway(Protocol):
    async def expire_session(self, session_id: uuid.UUID) -> dict[str, Any]: ...

    async def counts(self, session_id: uuid.UUID) -> dict[str, int]: ...


class AuthClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def get_user(self, user_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.get(f"/internal/users/{user_id}")  # type: ignore[no-any-return]

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        if not ids:
            return {}
        users = await self._c.post(
            "/internal/users/lookup", json={"ids": [str(i) for i in set(ids)]}
        )
        return {uuid.UUID(u["id"]): u for u in users}


class AttendanceClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def expire_session(self, session_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.post(f"/internal/sessions/{session_id}/expire")  # type: ignore[no-any-return]

    async def counts(self, session_id: uuid.UUID) -> dict[str, int]:
        return await self._c.get(f"/internal/sessions/{session_id}/counts")  # type: ignore[no-any-return]

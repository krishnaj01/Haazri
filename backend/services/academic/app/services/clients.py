"""Typed wrappers over other services' /internal APIs (Protocols so tests can inject fakes)."""

import uuid
from typing import Any, Protocol

from common.internal import InternalClient


class AuthDirectory(Protocol):
    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]: ...

    async def by_emails(self, emails: list[str]) -> dict[str, dict[str, Any]]: ...

    async def provision(
        self, users: list[dict[str, str]], actor: dict[str, str], *, dry_run: bool
    ) -> dict[str, Any]: ...


class SessionDirectory(Protocol):
    async def lecture_count(self, offering_id: uuid.UUID) -> int: ...


class AuthClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        if not ids:
            return {}
        users = await self._c.post(
            "/internal/users/lookup", json={"ids": [str(i) for i in set(ids)]}
        )
        return {uuid.UUID(u["id"]): u for u in users}

    async def by_emails(self, emails: list[str]) -> dict[str, dict[str, Any]]:
        if not emails:
            return {}
        users = await self._c.post("/internal/users/by-emails", json={"emails": emails})
        return {u["email"].lower(): u for u in users}

    async def provision(
        self, users: list[dict[str, str]], actor: dict[str, str], *, dry_run: bool
    ) -> dict[str, Any]:
        return await self._c.post(  # type: ignore[no-any-return]
            "/internal/users/provision", json={"users": users, "dry_run": dry_run, **actor}
        )


class SessionClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def lecture_count(self, offering_id: uuid.UUID) -> int:
        body = await self._c.get(f"/internal/offerings/{offering_id}/lecture-count")
        return int(body["count"])

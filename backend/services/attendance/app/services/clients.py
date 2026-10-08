"""Typed wrappers over the auth, session and academic services' /internal APIs."""

import uuid
from typing import Any, Protocol

from common.internal import InternalClient


class AuthGateway(Protocol):
    async def assertion_options(self, student_id: uuid.UUID) -> dict[str, Any]: ...

    async def assertion_verify(
        self, student_id: uuid.UUID, credential: dict[str, Any], expected_challenge: str
    ) -> dict[str, Any]: ...

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]: ...


class SessionGateway(Protocol):
    async def validate(
        self, *, token: str, student_id: uuid.UUID, scanned_at: int, received_at: int
    ) -> dict[str, Any]: ...

    async def get(self, session_id: uuid.UUID) -> dict[str, Any]: ...

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]: ...

    async def lectures_held(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]: ...


class AcademicGateway(Protocol):
    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]: ...

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]: ...

    async def roster(self, offering_id: uuid.UUID) -> list[uuid.UUID]: ...


class AuthClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def assertion_options(self, student_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.post(  # type: ignore[no-any-return]
            "/internal/webauthn/assertion/options", json={"student_id": str(student_id)}
        )

    async def assertion_verify(
        self, student_id: uuid.UUID, credential: dict[str, Any], expected_challenge: str
    ) -> dict[str, Any]:
        return await self._c.post(  # type: ignore[no-any-return]
            "/internal/webauthn/assertion/verify",
            json={
                "student_id": str(student_id),
                "credential": credential,
                "expected_challenge": expected_challenge,
            },
        )

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        if not ids:
            return {}
        users = await self._c.post(
            "/internal/users/lookup", json={"ids": [str(i) for i in set(ids)]}
        )
        return {uuid.UUID(u["id"]): u for u in users}


class SessionClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def validate(
        self, *, token: str, student_id: uuid.UUID, scanned_at: int, received_at: int
    ) -> dict[str, Any]:
        return await self._c.post(  # type: ignore[no-any-return]
            "/internal/qr/validate",
            json={
                "token": token,
                "student_id": str(student_id),
                "scanned_at": scanned_at,
                "received_at": received_at,
            },
        )

    async def get(self, session_id: uuid.UUID) -> dict[str, Any]:
        return await self._c.get(f"/internal/sessions/{session_id}")  # type: ignore[no-any-return]

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        if not ids:
            return {}
        rows = await self._c.post(
            "/internal/sessions/lookup", json={"ids": [str(i) for i in set(ids)]}
        )
        return {uuid.UUID(r["id"]): r for r in rows}

    async def lectures_held(self, offering_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not offering_ids:
            return {}
        rows = await self._c.post(
            "/internal/offerings/stats",
            json={"offering_ids": [str(i) for i in set(offering_ids)]},
        )
        return {uuid.UUID(r["offering_id"]): int(r["lectures_held"]) for r in rows}


class AcademicClient:
    def __init__(self, client: InternalClient) -> None:
        self._c = client

    async def lookup(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
        if not ids:
            return {}
        rows = await self._c.post(
            "/internal/offerings/lookup", json={"ids": [str(i) for i in set(ids)]}
        )
        return {uuid.UUID(r["id"]): r for r in rows}

    async def student_offerings(self, student_id: uuid.UUID) -> list[uuid.UUID]:
        body = await self._c.get(f"/internal/students/{student_id}/offerings")
        return [uuid.UUID(i) for i in body["offering_ids"]]

    async def roster(self, offering_id: uuid.UUID) -> list[uuid.UUID]:
        body = await self._c.get(f"/internal/offerings/{offering_id}/roster")
        return [uuid.UUID(i) for i in body["student_ids"]]

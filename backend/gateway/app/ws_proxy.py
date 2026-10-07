"""WebSocket relay: client <-> gateway <-> session-service (QR + live counts)."""

import asyncio
import contextlib

import websockets
from fastapi import WebSocket, WebSocketDisconnect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from common.logging import get_logger

log = get_logger(__name__)
CLOSE_UNAUTHORIZED = 4401
CLOSE_UPSTREAM_DOWN = 1013  # try again later


def to_ws_url(http_base: str, path: str, query: str) -> str:
    base = http_base.replace("https://", "wss://").replace("http://", "ws://").rstrip("/")
    return f"{base}{path}" + (f"?{query}" if query else "")


async def relay(websocket: WebSocket, upstream_url: str) -> None:
    try:
        upstream = await websockets.connect(upstream_url, open_timeout=5, max_size=2**16)
    except InvalidStatus:
        # Upstream refused the handshake (bad/expired ticket).
        await websocket.close(code=CLOSE_UNAUTHORIZED)
        return
    except (OSError, TimeoutError) as exc:
        log.warning("ws_upstream_unavailable", error=str(exc))
        await websocket.close(code=CLOSE_UPSTREAM_DOWN)
        return

    await websocket.accept()

    async def client_to_upstream() -> None:
        while True:
            await upstream.send(await websocket.receive_text())

    async def upstream_to_client() -> None:
        async for message in upstream:
            await websocket.send_text(message if isinstance(message, str) else message.decode())

    tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(
                asyncio.CancelledError, ConnectionClosed, WebSocketDisconnect, Exception
            ):
                await task
        code = upstream.close_code or 1000
        with contextlib.suppress(Exception):
            await upstream.close()
        with contextlib.suppress(Exception):
            await websocket.close(code=code if code >= 1000 else 1000)

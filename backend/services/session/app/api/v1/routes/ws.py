"""Professor live screen: rotating QR + live counts + status, over one WebSocket.

Auth uses a single-use ticket (POST /sessions/{id}/ws-ticket) so the JWT never appears
in a URL. Status/count events arrive through Redis pub/sub, so any replica can serve
any socket.
"""

import asyncio
import contextlib
import json
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models import LectureSession, SessionStatus
from app.services.realtime import channel
from app.services.session_service import SessionService, status_event
from common.errors import AppError
from common.logging import get_logger
from common.time import from_ms, now_ms, to_ms

router = APIRouter(tags=["realtime"])
log = get_logger(__name__)

CLOSE_UNAUTHORIZED = 4401
CLOSE_NOT_FOUND = 4404


async def _send(ws: WebSocket, message: dict[str, Any]) -> None:
    await ws.send_text(json.dumps(message, default=str))


@router.websocket("/ws/sessions/{session_id}")
async def session_socket(websocket: WebSocket, session_id: uuid.UUID, ticket: str = "") -> None:
    app = websocket.app
    redis = app.state.redis
    async with app.state.db.sessionmaker() as db:
        svc = SessionService(db, redis, app.state.settings, app.state.secret_box)
        try:
            user_id = await svc.redeem_ws_ticket(ticket, session_id)
        except AppError:
            user_id = None
        if user_id is None:
            await websocket.close(code=CLOSE_UNAUTHORIZED)
            return
        session = await svc.sessions.get(session_id)
    if session is None:
        await websocket.close(code=CLOSE_NOT_FOUND)
        return

    await websocket.accept()
    pubsub = redis.pubsub()
    await pubsub.subscribe(channel(session_id))
    state: dict[str, Any] = {"session": session, "shown": None}

    async def send_qr() -> None:
        """Push the current QR, or tell the screen to hide it once check-in has closed.

        No QR is generated or sent while check-in is closed, so idle projectors cost nothing.
        """
        current: LectureSession = state["session"]
        if current.qr_visible(from_ms(now_ms())):
            state["shown"] = True
            await _send(
                websocket, {"type": "qr", **svc.current_qr(current).model_dump(mode="json")}
            )
        elif state["shown"] is not False and current.status == SessionStatus.ACTIVE:
            state["shown"] = False
            await _send(websocket, {"type": "qr_hidden", "reason": "check_in_closed"})

    async def ticker() -> None:
        rotation_ms = app.state.settings.qr_rotation_seconds * 1000
        while True:
            await send_qr()
            now = now_ms()
            wait_ms = rotation_ms - now % rotation_ms
            closes = state["session"].check_in_closes_at
            if state["shown"] and closes is not None and now < to_ms(closes) < now + wait_ms:
                wait_ms = to_ms(closes) - now  # hide the QR exactly when check-in closes
            await asyncio.sleep(wait_ms / 1000 + 0.01)

    async def forwarder() -> None:
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            data = json.loads(message["data"])
            if data.get("type") == "status":
                current = state["session"]
                current.status = SessionStatus(data["session"]["status"])
                closes = data["session"].get("check_in_closes_at")
                current.check_in_closes_at = datetime.fromisoformat(closes) if closes else None
                await _send(websocket, data)
                await send_qr()  # phase change => new QR immediately
                if current.status == SessionStatus.CLOSED:
                    return
            else:
                await _send(websocket, data)

    async def receiver() -> None:
        while True:
            text = await websocket.receive_text()
            if text == "ping":
                await _send(websocket, {"type": "pong", "server_time": now_ms()})

    await _send(websocket, status_event(session))
    try:
        counts = await app.state.attendance_client.counts(session_id)
        await _send(websocket, {"type": "counts", **counts})
    except AppError as exc:
        log.warning("initial_counts_unavailable", session_id=str(session_id), error=exc.code)

    tasks = [asyncio.create_task(t()) for t in (ticker, forwarder, receiver)]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except WebSocketDisconnect:  # pragma: no cover - surfaced via task results
        pass
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, Exception):
                await task
        with contextlib.suppress(Exception):
            await pubsub.unsubscribe(channel(session_id))
            await pubsub.aclose()
        with contextlib.suppress(Exception):
            await websocket.close()

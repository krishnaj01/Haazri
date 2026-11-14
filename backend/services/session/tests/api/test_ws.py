"""Live professor screen over WebSocket (ticket auth, QR rotation, relayed events).

Starlette's TestClient drives the socket from its own event loop/thread, so this module
uses a NullPool engine, and publishes events through the TestClient's portal (i.e. on the
app's own loop) to mimic another replica publishing to Redis.
"""

import json
import uuid

import fakeredis
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from common.db import Database
from tests.conftest import build_app, live_session


@pytest.fixture
def server() -> fakeredis.FakeServer:
    return fakeredis.FakeServer()


@pytest.fixture
async def ws_env(pg_url, settings, fake_academic, fake_attendance, server, client, world):  # type: ignore[no-untyped-def]
    """A live lecture (created through the normal async client) + a TestClient app for sockets."""
    session, headers = await live_session(client, world)
    engine = create_async_engine(pg_url, poolclass=NullPool)
    redis = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    app = build_app(settings, Database.from_engine(engine), redis, fake_academic, fake_attendance)
    yield app, session, headers
    await engine.dispose()


async def _ticket(client, server, session_id, headers) -> str:  # type: ignore[no-untyped-def]
    resp = await client.post(f"/api/v1/sessions/{session_id}/ws-ticket", headers=headers)
    ticket = resp.json()["ticket"]
    # Seed the ticket into the socket app's fake server through a client bound to *this*
    # loop; the app's own client must only ever be used on the TestClient's loop.
    seed = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    await seed.set(
        f"ws:ticket:{ticket}", json.dumps({"user_id": str(uuid.uuid4()), "session_id": session_id})
    )
    await seed.aclose()
    return ticket


def _receive_until(ws, kind: str, limit: int = 10) -> dict:  # type: ignore[no-untyped-def,type-arg]
    for _ in range(limit):
        msg = json.loads(ws.receive_text())
        if msg["type"] == kind:
            return msg
    raise AssertionError(f"no {kind} message")


async def test_rejects_missing_or_bad_ticket(ws_env) -> None:
    app, session, _ = ws_env
    with TestClient(app) as tc:
        for url in (
            f"/api/v1/ws/sessions/{session['id']}",
            f"/api/v1/ws/sessions/{session['id']}?ticket=nope",
        ):
            with pytest.raises(WebSocketDisconnect) as exc, tc.websocket_connect(url):
                pass
            assert exc.value.code == 4401


async def test_ticket_bound_to_session(ws_env, client, server) -> None:
    app, session, headers = ws_env
    ticket = await _ticket(client, server, session["id"], headers)
    with TestClient(app) as tc:
        with (
            pytest.raises(WebSocketDisconnect) as exc,
            tc.websocket_connect(f"/api/v1/ws/sessions/{uuid.uuid4()}?ticket={ticket}"),
        ):
            pass
        assert exc.value.code == 4401


async def test_stream_status_counts_qr_and_events(ws_env, client, fake_attendance, server) -> None:
    app, session, headers = ws_env
    fake_attendance.count_values = {"temporary": 3, "confirmed": 1, "expired": 0}
    ticket = await _ticket(client, server, session["id"], headers)

    channel = f"session:{session['id']}"
    with (
        TestClient(app) as tc,
        tc.websocket_connect(f"/api/v1/ws/sessions/{session['id']}?ticket={ticket}") as ws,
    ):

        def publish(message: dict) -> None:  # type: ignore[type-arg]
            tc.portal.call(app.state.redis.publish, channel, json.dumps(message))

        status = json.loads(ws.receive_text())
        assert status["type"] == "status" and status["session"]["status"] == "ACTIVE"
        counts = _receive_until(ws, "counts")
        assert counts["temporary"] == 3 and counts["confirmed"] == 1
        qr = _receive_until(ws, "qr")
        assert qr["phase"] == "START" and qr["token"]

        ws.send_text("ping")
        assert _receive_until(ws, "pong")["server_time"] > 0

        # An event published by any replica (e.g. attendance-service) is relayed.
        publish({"type": "counts", "temporary": 4, "confirmed": 1, "expired": 0})
        assert _receive_until(ws, "counts")["temporary"] == 4

        # A status change flips the QR phase immediately.
        final = dict(session, status="FINAL_VERIFICATION")
        publish({"type": "status", "session": final})
        assert _receive_until(ws, "status")["session"]["status"] == "FINAL_VERIFICATION"
        assert _receive_until(ws, "qr")["phase"] == "FINAL"

        closed = dict(session, status="CLOSED")
        publish({"type": "status", "session": closed})
        assert _receive_until(ws, "status")["session"]["status"] == "CLOSED"
        with pytest.raises(WebSocketDisconnect):
            for _ in range(5):
                ws.receive_text()


async def test_counts_unavailable_does_not_break_socket(
    ws_env, client, fake_attendance, server
) -> None:
    app, session, headers = ws_env
    fake_attendance.fail = True
    ticket = await _ticket(client, server, session["id"], headers)
    with (
        TestClient(app) as tc,
        tc.websocket_connect(f"/api/v1/ws/sessions/{session['id']}?ticket={ticket}") as ws,
    ):
        assert json.loads(ws.receive_text())["type"] == "status"
        assert _receive_until(ws, "qr")["phase"] == "START"


async def test_qr_hidden_when_check_in_closed_and_back_on_reopen(
    ws_env, client, server, db
) -> None:
    """No QR is pushed while check-in is closed; a reopen status brings it back at once."""
    from datetime import timedelta

    from app.models import LectureSession
    from common.time import utcnow

    app, session, headers = ws_env
    row = await db.get(LectureSession, uuid.UUID(session["id"]), populate_existing=True)
    row.check_in_closes_at = utcnow() - timedelta(seconds=1)
    await db.commit()
    ticket = await _ticket(client, server, session["id"], headers)
    channel = f"session:{session['id']}"
    with (
        TestClient(app) as tc,
        tc.websocket_connect(f"/api/v1/ws/sessions/{session['id']}?ticket={ticket}") as ws,
    ):
        assert json.loads(ws.receive_text())["type"] == "status"
        hidden = _receive_until(ws, "qr_hidden")
        assert hidden["reason"] == "check_in_closed"
        reopened = dict(session, check_in_closes_at=(utcnow() + timedelta(minutes=10)).isoformat())
        tc.portal.call(
            app.state.redis.publish, channel, json.dumps({"type": "status", "session": reopened})
        )
        assert _receive_until(ws, "qr")["phase"] == "START"


async def test_stop_check_in_hides_qr_on_the_socket(ws_env, client, server) -> None:
    """A status with check-in closed (stop-check-in) makes the socket hide the QR at once."""
    from datetime import timedelta

    from common.time import utcnow

    app, session, headers = ws_env
    ticket = await _ticket(client, server, session["id"], headers)
    channel = f"session:{session['id']}"
    with (
        TestClient(app) as tc,
        tc.websocket_connect(f"/api/v1/ws/sessions/{session['id']}?ticket={ticket}") as ws,
    ):
        assert _receive_until(ws, "qr")["phase"] == "START"
        stopped = dict(session, check_in_closes_at=(utcnow() - timedelta(seconds=1)).isoformat())
        tc.portal.call(
            app.state.redis.publish, channel, json.dumps({"type": "status", "session": stopped})
        )
        assert _receive_until(ws, "qr_hidden")["reason"] == "check_in_closed"

"""WebSocket relay against a real local websockets server (the upstream)."""

import socket
import threading
from collections.abc import Iterator
from http import HTTPStatus

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from websockets.sync.server import serve

from app.config import Settings
from app.main import create_app
from app.ws_proxy import to_ws_url


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture
def upstream_port() -> Iterator[int]:
    def handler(ws) -> None:  # type: ignore[no-untyped-def]
        ws.send('{"type":"status"}')
        for message in ws:
            if message == "bye":
                ws.close(code=4000)
                return
            ws.send(f"echo:{message}")

    def check_ticket(connection, request):  # type: ignore[no-untyped-def]
        if "ticket=good" not in request.path:
            return connection.respond(HTTPStatus.FORBIDDEN, "bad ticket\n")
        return None

    port = free_port()
    server = serve(handler, "127.0.0.1", port, process_request=check_ticket)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield port
    server.shutdown()


def gateway(port: int) -> TestClient:
    settings = Settings(
        environment="test",
        session_service_url=f"http://127.0.0.1:{port}",
        rate_limit_enabled=False,
        redis_url="redis://127.0.0.1:1/0",
        jwt_public_key=None,
    )
    app = create_app(settings)
    import fakeredis

    from common.testing.keys import make_verifier

    app.state.redis = fakeredis.aioredis.FakeRedis()
    app.state.jwt_verifier = make_verifier()
    return TestClient(app)


def test_relays_both_directions(upstream_port) -> None:
    with (
        gateway(upstream_port) as tc,
        tc.websocket_connect("/api/v1/ws/sessions/1?ticket=good") as ws,
    ):
        assert ws.receive_text() == '{"type":"status"}'
        ws.send_text("ping")
        assert ws.receive_text() == "echo:ping"


def test_upstream_close_code_propagates(upstream_port) -> None:
    with (
        gateway(upstream_port) as tc,
        tc.websocket_connect("/api/v1/ws/sessions/1?ticket=good") as ws,
    ):
        ws.receive_text()
        ws.send_text("bye")
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 4000


def test_rejected_ticket(upstream_port) -> None:
    with gateway(upstream_port) as tc:
        with (
            pytest.raises(WebSocketDisconnect) as exc,
            tc.websocket_connect("/api/v1/ws/sessions/1?ticket=bad"),
        ):
            pass
        assert exc.value.code == 4401


def test_upstream_unavailable() -> None:
    with gateway(free_port()) as tc:
        with (
            pytest.raises(WebSocketDisconnect) as exc,
            tc.websocket_connect("/api/v1/ws/sessions/1?ticket=good"),
        ):
            pass
        assert exc.value.code == 1013


def test_unknown_ws_route(upstream_port) -> None:
    with gateway(upstream_port) as tc:
        with pytest.raises(WebSocketDisconnect) as exc, tc.websocket_connect("/api/v1/sessions/1"):
            pass
        assert exc.value.code == 4404


def test_ws_url_builder() -> None:
    assert (
        to_ws_url("http://session:8000/", "/api/v1/ws/x", "ticket=t")
        == "ws://session:8000/api/v1/ws/x?ticket=t"
    )
    assert to_ws_url("https://s", "/p", "") == "wss://s/p"

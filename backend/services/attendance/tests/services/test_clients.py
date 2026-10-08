import uuid

import httpx
import respx

from app.services.clients import AcademicClient, AuthClient, SessionClient
from common.internal import InternalClient

BASE = "http://svc.test"


@respx.mock
async def test_auth_client() -> None:
    sid = uuid.uuid4()
    opts = respx.post(f"{BASE}/internal/webauthn/assertion/options").mock(
        return_value=httpx.Response(200, json={"options": {}, "challenge": "c"})
    )
    ver = respx.post(f"{BASE}/internal/webauthn/assertion/verify").mock(
        return_value=httpx.Response(200, json={"credential_id": str(sid), "sign_count": 2})
    )
    respx.post(f"{BASE}/internal/users/lookup").mock(
        return_value=httpx.Response(200, json=[{"id": str(sid)}])
    )
    c = AuthClient(InternalClient(BASE, "t"))
    assert (await c.assertion_options(sid))["challenge"] == "c"
    assert (await c.assertion_verify(sid, {"a": 1}, "c"))["sign_count"] == 2
    assert b'"expected_challenge":"c"' in ver.calls[0].request.content.replace(b" ", b"")
    assert opts.called
    assert await c.lookup([sid]) == {sid: {"id": str(sid)}}
    assert await c.lookup([]) == {}


@respx.mock
async def test_session_client() -> None:
    sid = uuid.uuid4()
    respx.post(f"{BASE}/internal/qr/validate").mock(
        return_value=httpx.Response(200, json={"phase": "START"})
    )
    respx.get(f"{BASE}/internal/sessions/{sid}").mock(
        return_value=httpx.Response(200, json={"id": str(sid)})
    )
    respx.post(f"{BASE}/internal/sessions/lookup").mock(
        return_value=httpx.Response(200, json=[{"id": str(sid)}])
    )
    respx.post(f"{BASE}/internal/offerings/stats").mock(
        return_value=httpx.Response(200, json=[{"offering_id": str(sid), "lectures_held": 3}])
    )
    c = SessionClient(InternalClient(BASE, "t"))
    assert (await c.validate(token="t", student_id=sid, scanned_at=1, received_at=2))[
        "phase"
    ] == "START"
    assert (await c.get(sid))["id"] == str(sid)
    assert await c.lookup([sid]) == {sid: {"id": str(sid)}}
    assert await c.lookup([]) == {}
    assert await c.lectures_held([sid]) == {sid: 3}
    assert await c.lectures_held([]) == {}


@respx.mock
async def test_academic_client() -> None:
    oid, sid = uuid.uuid4(), uuid.uuid4()
    respx.post(f"{BASE}/internal/offerings/lookup").mock(
        return_value=httpx.Response(200, json=[{"id": str(oid), "course_code": "CS1"}])
    )
    respx.get(f"{BASE}/internal/students/{sid}/offerings").mock(
        return_value=httpx.Response(200, json={"offering_ids": [str(oid)]})
    )
    respx.get(f"{BASE}/internal/offerings/{oid}/roster").mock(
        return_value=httpx.Response(200, json={"student_ids": [str(sid)]})
    )
    c = AcademicClient(InternalClient(BASE, "t"))
    assert (await c.lookup([oid]))[oid]["course_code"] == "CS1"
    assert await c.lookup([]) == {}
    assert await c.student_offerings(sid) == [oid]
    assert await c.roster(oid) == [sid]

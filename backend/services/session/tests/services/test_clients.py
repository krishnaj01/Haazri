import uuid

import httpx
import pytest
import respx

from app.services.clients import AcademicClient, AttendanceClient
from common.errors import ServiceUnavailable
from common.internal import InternalClient, UpstreamError

BASE = "http://svc.test"


@pytest.fixture
def internal() -> InternalClient:
    return InternalClient(BASE, "tok")


@respx.mock
async def test_academic_client(internal) -> None:
    oid, sid = uuid.uuid4(), uuid.uuid4()
    route = respx.get(f"{BASE}/internal/offerings/{oid}").mock(
        return_value=httpx.Response(200, json={"id": str(oid)})
    )
    check = respx.post(f"{BASE}/internal/enrollments/check").mock(
        return_value=httpx.Response(200, json={"enrolled": True})
    )
    respx.get(f"{BASE}/internal/students/{sid}/offerings").mock(
        return_value=httpx.Response(200, json={"offering_ids": [str(oid)]})
    )
    client = AcademicClient(internal)
    assert (await client.get_offering(oid))["id"] == str(oid)
    assert route.calls[0].request.headers["X-Internal-Token"] == "tok"
    assert await client.is_enrolled(oid, sid) is True
    assert b'"student_id"' in check.calls[0].request.content
    assert await client.student_offerings(sid) == [oid]


@respx.mock
async def test_attendance_client(internal) -> None:
    sid = uuid.uuid4()
    respx.post(f"{BASE}/internal/sessions/{sid}/expire").mock(
        return_value=httpx.Response(200, json={"expired": 2})
    )
    respx.get(f"{BASE}/internal/sessions/{sid}/counts").mock(
        return_value=httpx.Response(200, json={"temporary": 1, "confirmed": 2, "expired": 0})
    )
    client = AttendanceClient(internal)
    assert await client.expire_session(sid) == {"expired": 2}
    assert (await client.counts(sid))["confirmed"] == 2


@respx.mock
async def test_upstream_error_envelope_is_propagated(internal) -> None:
    respx.get(f"{BASE}/internal/users/x").mock(
        return_value=httpx.Response(
            404, json={"error": {"code": "user_not_found", "message": "nope"}}
        )
    )
    with pytest.raises(UpstreamError) as exc:
        await internal.get("/internal/users/x")
    assert exc.value.status_code == 404 and exc.value.code == "user_not_found"


@respx.mock
async def test_unreachable_upstream(internal) -> None:
    respx.get(f"{BASE}/x").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(ServiceUnavailable):
        await internal.get("/x")

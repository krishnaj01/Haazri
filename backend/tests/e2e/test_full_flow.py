"""One lecture, end to end, through the public gateway only."""

import asyncio
import json
import ssl
import time

import pytest
import websockets

from common.security.rbac import Role
from tests.e2e.conftest import BASE_URL, INSECURE_TLS, register_device

pytestmark = pytest.mark.skipif(not BASE_URL, reason="E2E_BASE_URL not set (no running stack)")


def now_ms() -> int:
    return int(time.time() * 1000)


async def scan(http, actor, qr_token):  # type: ignore[no-untyped-def]
    opts = await http.post(
        "/api/v1/attendance/scan/options",
        headers=actor.headers,
        json={"qr_token": qr_token, "scanned_at": now_ms()},
    )
    assert opts.status_code == 200, opts.text
    body = opts.json()
    if body["outcome"] != "challenge":
        return body
    assertion = actor.authenticator.get(body["options"])
    resp = await http.post(
        "/api/v1/attendance/scan/verify",
        headers=actor.headers,
        json={"session_id": body["session_id"], "phase": body["phase"], "assertion": assertion},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_platform_health(http) -> None:
    body = (await http.get("/health")).json()
    assert body["status"] == "ok", body


async def test_internal_routes_are_not_exposed(http) -> None:
    assert (await http.post("/internal/qr/validate", json={})).status_code == 404
    assert (await http.get("/api/v1/internal/users/x")).status_code == 404


async def test_full_lecture(http, seed) -> None:
    admin, prof = await seed(Role.ADMIN), await seed(Role.PROFESSOR)
    alice, bob, carol = await seed(Role.STUDENT), await seed(Role.STUDENT), await seed(Role.STUDENT)
    for student in (alice, bob, carol):
        await register_device(http, student)

    # Admin sets up the semester, course, offering and enrollments via the bulk import API.
    tag = prof.id.hex[:5].upper()
    code, sem = f"E2E{tag}", f"E2E-{tag}"

    async def load(kind: str, rows: list[dict[str, object]]) -> dict[str, object]:
        resp = await http.post(
            f"/api/v1/academic/imports/{kind}", headers=admin.headers, json={"rows": rows}
        )
        assert resp.status_code == 200, resp.text
        report = resp.json()
        assert report["errors"] == [] and report["created"] == len(rows), report
        return report

    await load(
        "semesters",
        [{"code": sem, "name": "E2E term", "start_date": "2026-07-01", "end_date": "2026-12-01"}],
    )
    await load("courses", [{"code": code, "name": "E2E Systems"}])
    await load(
        "offerings",
        [{"course_code": code, "semester_code": sem, "professor_emails": prof.email}],
    )
    await load(
        "enrollments",
        [
            {"semester_code": sem, "course_code": code, "student_email": s.email}
            for s in (alice, bob)
        ],
    )
    offerings = (await http.get("/api/v1/academic/offerings", headers=prof.headers)).json()
    offering_id = next(o["id"] for o in offerings["items"] if o["course"]["code"] == code)

    # Professor starts a lecture (enrolled students only) and opens the live socket.
    session = (
        await http.post(
            "/api/v1/sessions",
            headers=prof.headers,
            json={"offering_id": offering_id},
        )
    ).json()
    sid = session["id"]
    assert (await http.post(f"/api/v1/sessions/{sid}/start", headers=prof.headers)).json()[
        "status"
    ] == "ACTIVE"
    ticket = (await http.post(f"/api/v1/sessions/{sid}/ws-ticket", headers=prof.headers)).json()[
        "ticket"
    ]
    ws_url = BASE_URL.replace("http", "ws", 1) + f"/api/v1/ws/sessions/{sid}?ticket={ticket}"

    ssl_ctx = None
    if ws_url.startswith("wss://") and INSECURE_TLS:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE
    async with websockets.connect(ws_url, ssl=ssl_ctx) as ws:
        first = json.loads(await asyncio.wait_for(ws.recv(), 5))
        assert first["type"] == "status" and first["session"]["status"] == "ACTIVE"

        # Both students scan the same shared START QR.
        qr = (await http.get(f"/api/v1/sessions/{sid}/qr", headers=prof.headers)).json()
        assert qr["phase"] == "START"
        assert (await scan(http, alice, qr["token"]))["outcome"] == "marked"
        assert (await scan(http, bob, qr["token"]))["outcome"] == "marked"
        assert (await scan(http, alice, qr["token"]))["outcome"] == "already_marked"
        # A student who is not enrolled is turned away before any WebAuthn ceremony.
        outsider = await http.post(
            "/api/v1/attendance/scan/options",
            headers=carol.headers,
            json={"qr_token": qr["token"], "scanned_at": now_ms()},
        )
        assert outsider.status_code == 403 and outsider.json()["error"]["code"] == "not_enrolled"

        # The professor's socket sees the live counts.
        seen = []
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            msg = json.loads(await asyncio.wait_for(ws.recv(), 8))
            seen.append(msg["type"])
            if msg["type"] == "counts" and msg["temporary"] == 2:
                break
        else:
            pytest.fail(f"never saw temporary=2 counts, got {seen}")
        assert "qr" in seen

    # End -> final QR; only Alice confirms.
    assert (
        await http.post(
            f"/api/v1/sessions/{sid}/end", headers=prof.headers, json={"final_window_seconds": 60}
        )
    ).json()["status"] == "FINAL_VERIFICATION"
    final_qr = (await http.get(f"/api/v1/sessions/{sid}/qr", headers=prof.headers)).json()
    assert final_qr["phase"] == "FINAL"
    # A START QR scanned now (after End) is rejected.
    late = await http.post(
        "/api/v1/attendance/scan/options",
        headers=bob.headers,
        json={"qr_token": qr["token"], "scanned_at": now_ms()},
    )
    assert late.status_code == 409
    assert (await scan(http, alice, final_qr["token"]))["outcome"] == "confirmed"

    assert (await http.post(f"/api/v1/sessions/{sid}/close", headers=prof.headers)).json()[
        "status"
    ] == "CLOSED"
    roster = (await http.get(f"/api/v1/attendance/sessions/{sid}", headers=prof.headers)).json()
    assert (
        roster["counts"]["confirmed"] == 1
        and roster["counts"]["temporary"] + roster["counts"]["expired"] == 1
    )

    # The sweeper expires Bob's unconfirmed record after the grace period.
    for _ in range(60):
        roster = (await http.get(f"/api/v1/attendance/sessions/{sid}", headers=prof.headers)).json()
        if roster["counts"]["expired"] == 1:
            break
        await asyncio.sleep(1)
    assert roster["counts"] == {"temporary": 0, "confirmed": 1, "expired": 1}

    summary = {
        s["course_code"]: s
        for s in (await http.get("/api/v1/attendance/me/summary", headers=alice.headers)).json()
    }
    assert summary[code]["percentage"] == 100.0
    bob_summary = {
        s["course_code"]: s
        for s in (await http.get("/api/v1/attendance/me/summary", headers=bob.headers)).json()
    }
    assert bob_summary[code]["percentage"] == 0.0 and bob_summary[code]["expired"] == 1

    csv = await http.get(f"/api/v1/attendance/sessions/{sid}/export.csv", headers=prof.headers)
    assert csv.status_code == 200 and alice.email in csv.text

    audit = (
        await http.get(
            "/api/v1/admin/audit", headers=admin.headers, params={"session_id": sid, "size": 100}
        )
    ).json()
    events = {e["event_type"] for e in audit["items"]}
    assert {
        "SESSION_CREATED",
        "SESSION_STARTED",
        "START_ATTENDANCE_ACCEPTED",
        "FINAL_VERIFICATION_STARTED",
        "ATTENDANCE_CONFIRMED",
        "SESSION_CLOSED",
        "ATTENDANCE_EXPIRED",
    } <= events


async def test_device_change_by_professor(http, seed) -> None:
    prof, student = await seed(Role.PROFESSOR), await seed(Role.STUDENT)
    await register_device(http, student)
    reviewers = (await http.get("/api/v1/devices/reviewers", headers=student.headers)).json()
    assert str(prof.id) in {r["id"] for r in reviewers}
    req = await http.post(
        "/api/v1/devices/change-request",
        headers=student.headers,
        json={"reason": "New phone", "reviewer_id": str(prof.id)},
    )
    assert req.status_code == 201 and req.json()["reviewer"]["id"] == str(prof.id)
    approved = await http.post(
        f"/api/v1/devices/change-requests/{req.json()['id']}/approve", headers=prof.headers, json={}
    )
    assert approved.json()["status"] == "APPROVED"
    await register_device(http, student)
    history = (
        await http.get(f"/api/v1/devices/students/{student.id}/history", headers=prof.headers)
    ).json()
    assert history["devices_used"] == 2 and [c["status"] for c in history["history"]] == [
        "ACTIVE",
        "REVOKED",
    ]

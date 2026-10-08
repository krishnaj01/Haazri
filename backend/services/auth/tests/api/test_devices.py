import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import RegistrationWindow
from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus
from common.time import utcnow
from tests.conftest import register_device

ME = "/api/v1/devices/me"
REQUEST = "/api/v1/devices/change-request"
REQUESTS = "/api/v1/devices/change-requests"
REVIEWERS = "/api/v1/devices/reviewers"


def _to(reviewer) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return {"reviewer_id": str(reviewer.id)}


async def _student_with_device(client, factory):  # type: ignore[no-untyped-def]
    student, headers = await factory.user_with_headers(Role.STUDENT)
    await register_device(client, headers)
    return student, headers


class TestMyDevices:
    async def test_fresh_student_can_register(self, client, factory) -> None:
        _, headers = await factory.user_with_headers()
        body = (await client.get(ME, headers=headers)).json()
        assert body == {
            "devices_used": 0,
            "active": None,
            "history": [],
            "pending_request": None,
            "open_window": None,
            "can_register": True,
        }

    async def test_registered_student(self, client, factory) -> None:
        _, headers = await _student_with_device(client, factory)
        body = (await client.get(ME, headers=headers)).json()
        assert body["active"]["status"] == "ACTIVE"
        assert body["devices_used"] == 1 and len(body["history"]) == 1
        assert body["can_register"] is False

    async def test_professor_has_no_device_page(self, client, factory) -> None:
        _, headers = await factory.user_with_headers(Role.PROFESSOR)
        assert (await client.get(ME, headers=headers)).status_code == 403


class TestReviewers:
    async def test_lists_active_professors_and_admins(self, client, factory) -> None:
        prof = await factory.user(Role.PROFESSOR)
        admin = await factory.user(Role.ADMIN)
        await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        await factory.user(Role.PROFESSOR, UserStatus.SUSPENDED)
        _, headers = await factory.user_with_headers()
        body = (await client.get(REVIEWERS, headers=headers)).json()
        assert {r["id"] for r in body} == {str(prof.id), str(admin.id)}
        assert {r["role"] for r in body} == {"PROFESSOR", "ADMIN"}
        assert set(body[0]) == {"id", "name", "email", "role"}

    async def test_professor_cannot_list_reviewers(self, client, factory) -> None:
        _, headers = await factory.user_with_headers(Role.PROFESSOR)
        assert (await client.get(REVIEWERS, headers=headers)).status_code == 403


class TestChangeRequest:
    async def test_request_does_not_revoke(self, client, factory) -> None:
        _, headers = await _student_with_device(client, factory)
        prof = await factory.user(Role.PROFESSOR)
        resp = await client.post(
            REQUEST, headers=headers, json={"reason": "Phone screen broke", **_to(prof)}
        )
        assert resp.status_code == 201 and resp.json()["status"] == "PENDING"
        assert resp.json()["reviewer"]["id"] == str(prof.id)
        body = (await client.get(ME, headers=headers)).json()
        assert body["active"]["status"] == "ACTIVE"
        assert body["pending_request"]["id"] == resp.json()["id"]
        assert body["pending_request"]["reviewer"] == {
            "id": str(prof.id),
            "name": prof.name,
            "email": prof.email,
            "role": "PROFESSOR",
        }

    async def test_audit_records_reviewer(self, client, factory, db) -> None:
        _, headers = await _student_with_device(client, factory)
        admin = await factory.user(Role.ADMIN)
        await client.post(REQUEST, headers=headers, json={"reason": "Lost phone", **_to(admin)})
        event = await db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "DEVICE_CHANGE_REQUESTED")
        )
        assert event.meta["reviewer_id"] == str(admin.id)

    async def test_duplicate_pending_blocked(self, client, factory) -> None:
        _, headers = await _student_with_device(client, factory)
        to = _to(await factory.user(Role.PROFESSOR))
        await client.post(REQUEST, headers=headers, json={"reason": "Lost phone", **to})
        dup = await client.post(REQUEST, headers=headers, json={"reason": "Lost again", **to})
        assert dup.status_code == 409 and dup.json()["error"]["code"] == "request_pending"

    async def test_reason_validation(self, client, factory) -> None:
        _, headers = await factory.user_with_headers()
        to = _to(await factory.user(Role.PROFESSOR))
        assert (
            await client.post(REQUEST, headers=headers, json={"reason": "x", **to})
        ).status_code == 422

    async def test_reviewer_required(self, client, factory) -> None:
        _, headers = await factory.user_with_headers()
        assert (
            await client.post(REQUEST, headers=headers, json={"reason": "Lost phone"})
        ).status_code == 422

    @pytest.mark.parametrize(
        ("role", "status"),
        [
            (Role.STUDENT, UserStatus.ACTIVE),
            (Role.PROFESSOR, UserStatus.PENDING_APPROVAL),
            (Role.PROFESSOR, UserStatus.SUSPENDED),
            (Role.ADMIN, UserStatus.SUSPENDED),
        ],
    )
    async def test_invalid_reviewer(self, client, factory, role, status) -> None:
        _, headers = await factory.user_with_headers()
        bad = await factory.user(role, status)
        resp = await client.post(
            REQUEST, headers=headers, json={"reason": "Lost phone", **_to(bad)}
        )
        assert resp.status_code == 400 and resp.json()["error"]["code"] == "invalid_reviewer"

    async def test_unknown_reviewer(self, client, factory) -> None:
        _, headers = await factory.user_with_headers()
        resp = await client.post(
            REQUEST,
            headers=headers,
            json={"reason": "Lost phone", "reviewer_id": str(uuid.uuid4())},
        )
        assert resp.json()["error"]["code"] == "invalid_reviewer"

    async def test_professor_cannot_request(self, client, factory) -> None:
        _, headers = await factory.user_with_headers(Role.PROFESSOR)
        to = _to(await factory.user(Role.ADMIN))
        assert (
            await client.post(REQUEST, headers=headers, json={"reason": "Lost phone", **to})
        ).status_code == 403


class TestReview:
    async def _pending(self, client, factory, role=Role.PROFESSOR):  # type: ignore[no-untyped-def]
        student, headers = await _student_with_device(client, factory)
        reviewer, r_headers = await factory.user_with_headers(role)
        req = (
            await client.post(
                REQUEST, headers=headers, json={"reason": "New phone", **_to(reviewer)}
            )
        ).json()
        return student, headers, req, reviewer, r_headers

    @pytest.mark.parametrize("role", [Role.PROFESSOR, Role.ADMIN])
    async def test_only_assigned_reviewer_lists(self, client, factory, role) -> None:
        student, _, req, _, r_headers = await self._pending(client, factory, role)
        page = (await client.get(REQUESTS, headers=r_headers, params={"status": "PENDING"})).json()
        assert page["total"] == 1
        item = page["items"][0]
        assert item["id"] == req["id"] and item["devices_used"] == 1
        assert item["student"]["email"] == student.email
        for other in (Role.PROFESSOR, Role.ADMIN):
            _, h = await factory.user_with_headers(other)
            assert (await client.get(REQUESTS, headers=h)).json()["total"] == 0

    async def test_other_reviewer_cannot_decide(self, client, factory) -> None:
        _, _, req, _, _ = await self._pending(client, factory)
        for role in (Role.PROFESSOR, Role.ADMIN):
            _, h = await factory.user_with_headers(role)
            for action in ("approve", "reject"):
                resp = await client.post(f"{REQUESTS}/{req['id']}/{action}", headers=h, json={})
                assert resp.status_code == 404

    async def test_student_cannot_list(self, client, factory) -> None:
        _, headers = await factory.user_with_headers()
        assert (await client.get(REQUESTS, headers=headers)).status_code == 403

    async def test_approve_revokes_and_opens_window(self, client, factory, db) -> None:
        _, s_headers, req, prof, p_headers = await self._pending(client, factory)
        resp = await client.post(
            f"{REQUESTS}/{req['id']}/approve", headers=p_headers, json={"note": "ok"}
        )
        assert resp.status_code == 200 and resp.json()["status"] == "APPROVED"
        assert resp.json()["reviewed_by"] == str(prof.id)

        mine = (await client.get(ME, headers=s_headers)).json()
        assert mine["active"] is None
        assert mine["history"][0]["status"] == "REVOKED"
        assert mine["history"][0]["revoked_by"] == str(prof.id)
        assert mine["open_window"] is not None and mine["can_register"] is True

        # Student registers the new phone through the window; window is consumed.
        await register_device(client, s_headers)
        mine = (await client.get(ME, headers=s_headers)).json()
        assert mine["devices_used"] == 2 and len(mine["history"]) == 2
        assert mine["open_window"] is None and mine["can_register"] is False
        window = await db.scalar(select(RegistrationWindow))
        assert window.used_at is not None

        events = set((await db.scalars(select(AuditEvent.event_type))).all())
        assert {
            "DEVICE_CHANGE_REQUESTED",
            "DEVICE_REVOKED",
            "REGISTRATION_WINDOW_OPENED",
            "DEVICE_CHANGE_APPROVED",
            "DEVICE_REGISTERED",
        } <= events
        approved = await db.scalar(
            select(AuditEvent).where(AuditEvent.event_type == "DEVICE_CHANGE_APPROVED")
        )
        assert approved.meta["reviewer_id"] == str(prof.id)

    async def test_reject(self, client, factory) -> None:
        _, s_headers, req, _, a_headers = await self._pending(client, factory, Role.ADMIN)
        resp = await client.post(
            f"{REQUESTS}/{req['id']}/reject", headers=a_headers, json={"note": "no"}
        )
        assert resp.json()["status"] == "REJECTED"
        mine = (await client.get(ME, headers=s_headers)).json()
        assert mine["active"]["status"] == "ACTIVE" and mine["pending_request"] is None

    async def test_cannot_review_twice(self, client, factory) -> None:
        _, _, req, _, h = await self._pending(client, factory, Role.ADMIN)
        await client.post(f"{REQUESTS}/{req['id']}/approve", headers=h, json={})
        again = await client.post(f"{REQUESTS}/{req['id']}/reject", headers=h, json={})
        assert (
            again.status_code == 409 and again.json()["error"]["code"] == "request_already_reviewed"
        )

    async def test_unknown_request(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.ADMIN)
        resp = await client.post(f"{REQUESTS}/{uuid.uuid4()}/approve", headers=h, json={})
        assert resp.status_code == 404

    async def test_student_cannot_approve(self, client, factory) -> None:
        _, s_headers, req, _, _ = await self._pending(client, factory)
        resp = await client.post(f"{REQUESTS}/{req['id']}/approve", headers=s_headers, json={})
        assert resp.status_code == 403


class TestRevokeAndWindow:
    async def test_professor_revokes_then_opens_window(self, client, factory) -> None:
        student, s_headers = await _student_with_device(client, factory)
        _, p_headers = await factory.user_with_headers(Role.PROFESSOR)
        active_id = (await client.get(ME, headers=s_headers)).json()["active"]["id"]

        resp = await client.post(
            f"/api/v1/devices/{active_id}/revoke", headers=p_headers, json={"reason": "stolen"}
        )
        assert resp.status_code == 200
        again = await client.post(
            f"/api/v1/devices/{active_id}/revoke", headers=p_headers, json={"reason": "x2x"}
        )
        assert again.json()["error"]["code"] == "already_revoked"

        # Revoked + no window => cannot self-register a new device.
        assert (await client.get(ME, headers=s_headers)).json()["can_register"] is False
        win = await client.post(
            "/api/v1/devices/register-window",
            headers=p_headers,
            json={"student_id": str(student.id), "hours": 2},
        )
        assert win.status_code == 201
        assert (await client.get(ME, headers=s_headers)).json()["can_register"] is True

    async def test_window_requires_revoked_device(self, client, factory) -> None:
        student, _ = await _student_with_device(client, factory)
        _, a_headers = await factory.user_with_headers(Role.ADMIN)
        resp = await client.post(
            "/api/v1/devices/register-window",
            headers=a_headers,
            json={"student_id": str(student.id)},
        )
        assert resp.json()["error"]["code"] == "device_still_active"

    async def test_window_for_non_student(self, client, factory) -> None:
        prof = await factory.user(Role.PROFESSOR)
        _, a_headers = await factory.user_with_headers(Role.ADMIN)
        resp = await client.post(
            "/api/v1/devices/register-window", headers=a_headers, json={"student_id": str(prof.id)}
        )
        assert resp.json()["error"]["code"] == "not_a_student"

    async def test_expired_window_not_usable(self, client, factory, db) -> None:
        student, s_headers = await _student_with_device(client, factory)
        _, a_headers = await factory.user_with_headers(Role.ADMIN)
        active_id = (await client.get(ME, headers=s_headers)).json()["active"]["id"]
        await client.post(
            f"/api/v1/devices/{active_id}/revoke", headers=a_headers, json={"reason": "lost"}
        )
        await client.post(
            "/api/v1/devices/register-window",
            headers=a_headers,
            json={"student_id": str(student.id)},
        )
        window = await db.scalar(select(RegistrationWindow))
        window.expires_at = utcnow() - timedelta(seconds=1)
        await db.commit()
        assert (
            await client.post("/api/v1/webauthn/register/options", headers=s_headers)
        ).status_code == 409

    async def test_student_cannot_revoke(self, client, factory) -> None:
        _, s_headers = await _student_with_device(client, factory)
        active_id = (await client.get(ME, headers=s_headers)).json()["active"]["id"]
        resp = await client.post(
            f"/api/v1/devices/{active_id}/revoke", headers=s_headers, json={"reason": "mine"}
        )
        assert resp.status_code == 403


class TestHistory:
    async def test_history_and_count_match(self, client, factory, db) -> None:
        student, s_headers = await _student_with_device(client, factory)
        admin, a_headers = await factory.user_with_headers(Role.ADMIN)
        for _ in range(2):
            req = (
                await client.post(
                    REQUEST, headers=s_headers, json={"reason": "switching", **_to(admin)}
                )
            ).json()
            await client.post(f"{REQUESTS}/{req['id']}/approve", headers=a_headers, json={})
            await register_device(client, s_headers)

        _, p_headers = await factory.user_with_headers(Role.PROFESSOR)
        body = (
            await client.get(f"/api/v1/devices/students/{student.id}/history", headers=p_headers)
        ).json()
        assert body["devices_used"] == 3 == len(body["history"])
        assert [c["status"] for c in body["history"]] == ["ACTIVE", "REVOKED", "REVOKED"]
        assert body["active"]["id"] == body["history"][0]["id"]
        assert all(c["revocation_reason"] for c in body["history"][1:])

    async def test_history_requires_reviewer(self, client, factory) -> None:
        student, s_headers = await _student_with_device(client, factory)
        resp = await client.get(f"/api/v1/devices/students/{student.id}/history", headers=s_headers)
        assert resp.status_code == 403

    async def test_history_unknown_student(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.ADMIN)
        assert (
            await client.get(f"/api/v1/devices/students/{uuid.uuid4()}/history", headers=h)
        ).status_code == 404

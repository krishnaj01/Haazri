import uuid

import pytest
from sqlalchemy import select

from app.models import RefreshToken
from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus
from tests.conftest import identity, login

USERS = "/api/v1/admin/users"


@pytest.fixture
async def admin(factory):  # type: ignore[no-untyped-def]
    return await factory.user_with_headers(Role.ADMIN)


class TestUserListing:
    async def test_filters_and_search(self, client, factory, admin) -> None:
        _, h = admin
        await factory.user(
            Role.PROFESSOR, UserStatus.PENDING_APPROVAL, email="p.pending@iitbhilai.ac.in"
        )
        await factory.user(Role.PROFESSOR, UserStatus.ACTIVE, email="p.active@iitbhilai.ac.in")
        await factory.user(Role.STUDENT, email="stud@iitbhilai.ac.in")

        pending = (
            await client.get(
                USERS, headers=h, params={"role": "PROFESSOR", "status": "PENDING_APPROVAL"}
            )
        ).json()
        assert [u["email"] for u in pending["items"]] == ["p.pending@iitbhilai.ac.in"]
        search = (await client.get(USERS, headers=h, params={"q": "STUD"})).json()
        assert search["total"] == 1
        page = (await client.get(USERS, headers=h, params={"size": 2, "page": 2})).json()
        assert page["total"] == 4 and page["pages"] == 2 and len(page["items"]) == 2

    @pytest.mark.parametrize("role", [Role.PROFESSOR, Role.STUDENT])
    async def test_only_admins_read_the_user_directory(self, client, factory, role) -> None:
        user, h = await factory.user_with_headers(role)
        assert (await client.get(USERS, headers=h)).status_code == 403
        assert (await client.get(f"{USERS}/{user.id}", headers=h)).status_code == 403

    async def test_get_one(self, client, factory, admin) -> None:
        _, h = admin
        user = await factory.user()
        assert (await client.get(f"{USERS}/{user.id}", headers=h)).json()["email"] == user.email
        assert (await client.get(f"{USERS}/{uuid.uuid4()}", headers=h)).status_code == 404

    async def test_page_size_validation(self, client, admin) -> None:
        _, h = admin
        assert (await client.get(USERS, headers=h, params={"size": 500})).status_code == 422


class TestProfessorApproval:
    async def test_approve_flow(self, client, factory, admin, db) -> None:
        actor, h = admin
        prof = await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        resp = await client.post(f"{USERS}/{prof.id}/approve", headers=h)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ACTIVE" and resp.json()["approved_at"]
        await db.refresh(prof)
        assert prof.approved_by == actor.id
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert "PROFESSOR_APPROVED" in events

    async def test_approved_professor_gets_active_token_on_refresh(
        self, client, oidc, factory, admin
    ) -> None:
        _, h = admin
        await login(client, oidc, identity("newprof@iitbhilai.ac.in"))
        token = (await client.post("/api/v1/auth/refresh")).json()["access_token"]
        reg = await client.post(
            "/api/v1/auth/register",
            json={"role": "PROFESSOR"},
            headers={"Authorization": f"Bearer {token}"},
        )
        prof_id = reg.json()["user"]["id"]
        await client.post(f"{USERS}/{prof_id}/approve", headers=h)
        refreshed = (await client.post("/api/v1/auth/refresh")).json()
        assert refreshed["user"]["status"] == "ACTIVE"

    async def test_reject_revokes_sessions(self, client, factory, admin, db) -> None:
        _, h = admin
        prof = await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        db.add(
            RefreshToken(
                user_id=prof.id,
                family_id=uuid.uuid4(),
                token_hash="h" * 64,
                expires_at=prof.created_at.replace(year=2099),
            )
        )
        await db.commit()
        resp = await client.post(
            f"{USERS}/{prof.id}/reject", headers=h, json={"reason": "Not faculty"}
        )
        assert resp.json()["status"] == "REJECTED" and resp.json()["status_reason"] == "Not faculty"
        token = await db.scalar(select(RefreshToken).where(RefreshToken.user_id == prof.id))
        await db.refresh(token)
        assert token.revoked_at is not None

    async def test_only_pending_professors(self, client, factory, admin) -> None:
        _, h = admin
        student = await factory.user(Role.STUDENT)
        resp = await client.post(f"{USERS}/{student.id}/approve", headers=h)
        assert resp.json()["error"]["code"] == "not_a_professor"
        active_prof = await factory.user(Role.PROFESSOR, UserStatus.ACTIVE)
        resp = await client.post(f"{USERS}/{active_prof.id}/approve", headers=h)
        assert resp.json()["error"]["code"] == "invalid_status_transition"

    async def test_professor_cannot_approve(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.PROFESSOR)
        pending = await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        assert (await client.post(f"{USERS}/{pending.id}/approve", headers=h)).status_code == 403


class TestSuspension:
    async def test_suspend_and_reactivate(self, client, factory, admin) -> None:
        _, h = admin
        student = await factory.user()
        resp = await client.post(
            f"{USERS}/{student.id}/suspend", headers=h, json={"reason": "abuse"}
        )
        assert resp.json()["status"] == "SUSPENDED"
        resp = await client.post(f"{USERS}/{student.id}/reactivate", headers=h)
        assert resp.json()["status"] == "ACTIVE"

    async def test_suspended_user_blocked(self, client, factory) -> None:
        user = await factory.user(Role.STUDENT, UserStatus.SUSPENDED)
        resp = await client.get("/api/v1/devices/me", headers=factory.headers(user))
        assert resp.json()["error"]["code"] == "account_suspended"

    async def test_cannot_suspend_self_or_admin(self, client, factory, admin) -> None:
        actor, h = admin
        resp = await client.post(f"{USERS}/{actor.id}/suspend", headers=h, json={})
        assert resp.json()["error"]["code"] == "self_action"
        other_admin = await factory.user(Role.ADMIN)
        resp = await client.post(f"{USERS}/{other_admin.id}/suspend", headers=h, json={})
        assert resp.json()["error"]["code"] == "cannot_modify_admin"

    async def test_reactivate_active_user_invalid(self, client, factory, admin) -> None:
        _, h = admin
        student = await factory.user()
        resp = await client.post(f"{USERS}/{student.id}/reactivate", headers=h)
        assert resp.status_code == 409


class TestStatsAndAudit:
    async def test_stats(self, client, factory, admin) -> None:
        _, h = admin
        await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        await factory.user(Role.STUDENT, UserStatus.SUSPENDED)
        await factory.user(None, UserStatus.ONBOARDING)
        body = (await client.get("/api/v1/admin/stats", headers=h)).json()
        assert body["users_by_role"] == {"ADMIN": 1, "PROFESSOR": 1, "STUDENT": 1, "UNASSIGNED": 1}
        assert body["pending_professors"] == 1 and body["suspended_users"] == 1
        assert body["pending_device_requests"] == 0

    async def test_stats_admin_only(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.PROFESSOR)
        assert (await client.get("/api/v1/admin/stats", headers=h)).status_code == 403

    async def test_audit_filters(self, client, factory, admin) -> None:
        actor, h = admin
        student = await factory.user()
        await client.post(f"{USERS}/{student.id}/suspend", headers=h, json={"reason": "x"})
        await client.post(f"{USERS}/{student.id}/reactivate", headers=h)
        page = (await client.get("/api/v1/admin/audit", headers=h)).json()
        assert page["total"] == 2
        assert page["items"][0]["event_type"] == "USER_REACTIVATED"  # newest first
        assert page["items"][0]["metadata"]["to"] == "ACTIVE"
        filtered = (
            await client.get(
                "/api/v1/admin/audit",
                headers=h,
                params={"event_type": "USER_SUSPENDED", "actor_id": str(actor.id)},
            )
        ).json()
        assert filtered["total"] == 1 and filtered["items"][0]["entity_id"] == str(student.id)

    async def test_audit_admin_only(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.PROFESSOR)
        assert (await client.get("/api/v1/admin/audit", headers=h)).status_code == 403


async def test_audit_time_and_session_filters(client, factory) -> None:
    from datetime import timedelta

    from common.time import utcnow

    _, h = await factory.user_with_headers(Role.ADMIN)
    student = await factory.user()
    await client.post(f"{USERS}/{student.id}/suspend", headers=h, json={})
    now = utcnow()
    params = {
        "since": (now - timedelta(minutes=5)).isoformat(),
        "until": (now + timedelta(minutes=5)).isoformat(),
        "entity_id": str(student.id),
    }
    assert (await client.get("/api/v1/admin/audit", headers=h, params=params)).json()["total"] == 1
    params["since"] = (now + timedelta(minutes=1)).isoformat()
    assert (await client.get("/api/v1/admin/audit", headers=h, params=params)).json()["total"] == 0
    other = {"session_id": str(uuid.uuid4())}
    assert (await client.get("/api/v1/admin/audit", headers=h, params=other)).json()["total"] == 0


class TestAuditSummary:
    async def test_counts_rejections_by_code_and_day(self, client, admin, db) -> None:
        from datetime import timedelta

        from common.time import utcnow

        _, h = admin
        now = utcnow()

        def ev(event_type, *, days_ago=0, code=None):  # type: ignore[no-untyped-def]
            return AuditEvent(
                ts=now - timedelta(days=days_ago),
                service="attendance",
                event_type=event_type,
                meta={"code": code} if code else {},
            )

        db.add_all(
            [
                ev("SCAN_REJECTED", code="scan_too_old"),
                ev("SCAN_REJECTED", code="scan_too_old", days_ago=2),
                ev("SCAN_REJECTED", code="not_enrolled"),
                ev("SCAN_REJECTED"),  # no code recorded
                ev("ATTENDANCE_CONFIRMED"),
                ev("SCAN_REJECTED", code="scan_too_old", days_ago=40),  # outside the window
            ]
        )
        await db.commit()
        resp = await client.get("/api/v1/admin/audit/summary", headers=h)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["days"] == 30 and len(body["daily_rejections"]) == 30
        assert body["scan_rejections"] == [
            {"key": "scan_too_old", "count": 2},
            {"key": "not_enrolled", "count": 1},
            {"key": "unknown", "count": 1},
        ]
        assert {"key": "SCAN_REJECTED", "count": 4} in body["by_event"]
        assert sum(d["count"] for d in body["daily_rejections"]) == 4
        assert body["daily_rejections"][-1]["count"] == 3

    async def test_empty_and_days_param(self, client, admin) -> None:
        _, h = admin
        body = (
            await client.get("/api/v1/admin/audit/summary", headers=h, params={"days": 7})
        ).json()
        assert (body["days"], body["scan_rejections"], len(body["daily_rejections"])) == (7, [], 7)

    @pytest.mark.parametrize("days", [0, 366])
    async def test_days_validated(self, client, admin, days) -> None:
        _, h = admin
        resp = await client.get("/api/v1/admin/audit/summary", headers=h, params={"days": days})
        assert resp.status_code == 422

    async def test_admin_only(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.PROFESSOR)
        assert (await client.get("/api/v1/admin/audit/summary", headers=h)).status_code == 403

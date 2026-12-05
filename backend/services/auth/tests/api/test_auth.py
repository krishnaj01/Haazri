from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import func, select

from app.models import RefreshToken, User
from common.audit import AuditEvent
from common.security.rbac import Role, UserStatus
from tests.conftest import FRONTEND, FakeOIDC, identity, login


def query(resp: httpx.Response) -> dict[str, list[str]]:
    return parse_qs(urlparse(resp.headers["location"]).query)


async def refresh(client: httpx.AsyncClient) -> httpx.Response:
    return await client.post("/api/v1/auth/refresh")


async def refresh_with(client: httpx.AsyncClient, raw: str) -> httpx.Response:
    """Present a specific refresh token, bypassing the client's cookie jar."""
    client.cookies.clear()
    return await client.post("/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={raw}"})


class TestGoogleLogin:
    async def test_login_redirects_to_google_with_state(
        self, client: httpx.AsyncClient, redis
    ) -> None:
        resp = await client.get("/api/v1/auth/google/login")
        assert resp.status_code == 302
        state = query(resp)["state"][0]
        assert await redis.get(f"oauth:state:{state}") is not None

    async def test_new_user_lands_in_onboarding(self, client, oidc: FakeOIDC, db) -> None:
        resp = await login(client, oidc, identity("new.student@iitbhilai.ac.in"), "/student")
        assert resp.status_code == 302
        assert resp.headers["location"].startswith(f"{FRONTEND}/auth/callback")
        assert query(resp)["next"] == ["/student"]
        assert "refresh_token" in resp.headers["set-cookie"]
        assert "httponly" in resp.headers["set-cookie"].lower()
        user = await db.scalar(select(User).where(User.email == "new.student@iitbhilai.ac.in"))
        assert user.status == UserStatus.ONBOARDING and user.role is None

    @pytest.mark.parametrize(
        ("email", "hd", "verified"),
        [
            ("someone@gmail.com", None, True),  # wrong domain, no hd
            ("someone@iitbhilai.ac.in", None, True),  # personal account spoofing the address
            ("someone@iitbhilai.ac.in", "evil.com", True),  # wrong hosted domain
            ("someone@evil.com", "iitbhilai.ac.in", True),  # hd ok, email domain wrong
            ("someone@iitbhilai.ac.in", "iitbhilai.ac.in", False),  # unverified email
            ("someone@cs.iitbhilai.ac.in", "iitbhilai.ac.in", True),  # unlisted subdomain
            ("someone@iitbhilai.ac.in", "students.evil.com", True),  # unlisted workspace
        ],
    )
    async def test_domain_restriction(self, client, oidc, db, email, hd, verified) -> None:
        resp = await login(client, oidc, identity(email, hd=hd, verified=verified))
        assert query(resp)["error"] == ["domain_not_allowed"]
        assert "set-cookie" not in resp.headers
        assert await db.scalar(select(func.count()).select_from(User)) == 0
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert events == ["LOGIN_DENIED_DOMAIN"]

    @pytest.mark.parametrize(
        ("email", "hd"),
        [
            ("s@students.iitbhilai.ac.in", "iitbhilai.ac.in"),  # second domain, primary workspace
            ("s@students.iitbhilai.ac.in", "students.iitbhilai.ac.in"),  # its own workspace
        ],
    )
    async def test_every_listed_domain_may_sign_in(self, client, oidc, db, email, hd) -> None:
        resp = await login(client, oidc, identity(email, hd=hd))
        assert "error" not in query(resp)
        assert await db.scalar(select(User).where(User.email == email)) is not None

    async def test_listed_test_login_skips_domain_rules(self, client, oidc, db, settings) -> None:
        settings.test_login_emails = ["tester@gmail.com"]
        resp = await login(client, oidc, identity("Tester@gmail.com", hd=None))
        assert "error" not in query(resp)
        denied = await login(client, oidc, identity("other@gmail.com", hd=None))
        assert query(denied)["error"] == ["domain_not_allowed"]
        unverified = await login(
            client, oidc, identity("tester@gmail.com", hd=None, verified=False)
        )
        assert query(unverified)["error"] == ["domain_not_allowed"]

    async def test_invalid_state_rejected(self, client) -> None:
        resp = await client.get(
            "/api/v1/auth/google/callback", params={"code": "x", "state": "nope"}
        )
        assert query(resp)["error"] == ["invalid_state"]

    async def test_state_is_single_use(self, client, oidc) -> None:
        start = await client.get("/api/v1/auth/google/login")
        state = query(start)["state"][0]
        oidc.identities["c"] = identity("a@iitbhilai.ac.in")
        first = await client.get(
            "/api/v1/auth/google/callback", params={"code": "c", "state": state}
        )
        assert "error" not in query(first)
        replay = await client.get(
            "/api/v1/auth/google/callback", params={"code": "c", "state": state}
        )
        assert query(replay)["error"] == ["invalid_state"]

    async def test_provider_error_and_cancel(self, client) -> None:
        resp = await client.get("/api/v1/auth/google/callback", params={"error": "access_denied"})
        assert query(resp)["error"] == ["access_denied"]

    async def test_bad_code_exchange(self, client) -> None:
        start = await client.get("/api/v1/auth/google/login")
        state = query(start)["state"][0]
        resp = await client.get(
            "/api/v1/auth/google/callback", params={"code": "unknown", "state": state}
        )
        assert query(resp)["error"] == ["oidc_exchange_failed"]

    @pytest.mark.parametrize("bad_next", ["//evil.com", "https://evil.com", "\\\\evil", "evil"])
    async def test_open_redirect_blocked(self, client, oidc, bad_next) -> None:
        resp = await login(client, oidc, identity("x@iitbhilai.ac.in"), bad_next)
        assert query(resp)["next"] == ["/"]

    async def test_returns_to_allow_listed_origin(self, client, oidc) -> None:
        resp = await login(
            client, oidc, identity("o@iitbhilai.ac.in"), "/student", origin="https://second.test/"
        )
        assert resp.headers["location"].startswith("https://second.test/auth/callback")

    @pytest.mark.parametrize(
        "origin", ["https://evil.test", "https://second.test.evil.com", "javascript:alert(1)"]
    )
    async def test_unknown_origin_falls_back_to_default(self, client, oidc, origin) -> None:
        resp = await login(client, oidc, identity("o2@iitbhilai.ac.in"), origin=origin)
        assert resp.headers["location"].startswith(f"{FRONTEND}/auth/callback")

    async def test_error_redirect_uses_origin(self, client, oidc) -> None:
        resp = await login(
            client, oidc, identity("x@gmail.com", hd=None), origin="https://second.test"
        )
        assert resp.headers["location"].startswith(
            "https://second.test/login?error=domain_not_allowed"
        )

    async def test_bootstrap_admin(self, client, oidc, db) -> None:
        await login(client, oidc, identity("boss@iitbhilai.ac.in"))
        data = (await refresh(client)).json()
        assert data["user"]["role"] == "ADMIN"
        assert data["user"]["status"] == "ACTIVE"

    async def test_existing_user_keeps_role(self, client, oidc, factory) -> None:
        await factory.user(Role.PROFESSOR, UserStatus.ACTIVE, email="prof@iitbhilai.ac.in")
        await login(client, oidc, identity("prof@iitbhilai.ac.in"))
        data = (await refresh(client)).json()
        assert data["user"]["role"] == "PROFESSOR"


class TestOnboarding:
    async def _onboard(self, client, oidc, email: str) -> str:
        await login(client, oidc, identity(email))
        return (await refresh(client)).json()["access_token"]

    async def test_student_becomes_active(self, client, oidc) -> None:
        token = await self._onboard(client, oidc, "stu@iitbhilai.ac.in")
        resp = await client.post(
            "/api/v1/auth/register",
            json={"role": "STUDENT"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["user"]["role"] == "STUDENT" and body["user"]["status"] == "ACTIVE"
        assert body["access_token"] != token

    async def test_professor_needs_approval(self, client, oidc) -> None:
        token = await self._onboard(client, oidc, "prof@iitbhilai.ac.in")
        resp = await client.post(
            "/api/v1/auth/register",
            json={"role": "PROFESSOR"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.json()["user"]["status"] == "PENDING_APPROVAL"
        # A pending professor is blocked from protected routes.
        pending = resp.json()["access_token"]
        blocked = await client.get(
            "/api/v1/admin/users", headers={"Authorization": f"Bearer {pending}"}
        )
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "pending_approval"

    async def test_cannot_self_select_admin(self, client, oidc) -> None:
        token = await self._onboard(client, oidc, "x@iitbhilai.ac.in")
        resp = await client.post(
            "/api/v1/auth/register",
            json={"role": "ADMIN"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 422

    async def test_cannot_register_twice(self, client, factory) -> None:
        _, headers = await factory.user_with_headers(Role.STUDENT)
        resp = await client.post(
            "/api/v1/auth/register", json={"role": "PROFESSOR"}, headers=headers
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "already_registered"

    async def test_stale_onboarding_token_after_register(self, client, factory) -> None:
        user = await factory.user(None, UserStatus.ONBOARDING)
        headers = factory.headers(user)
        assert (
            await client.post("/api/v1/auth/register", json={"role": "STUDENT"}, headers=headers)
        ).status_code == 200
        again = await client.post(
            "/api/v1/auth/register", json={"role": "STUDENT"}, headers=headers
        )
        assert again.status_code == 409

    async def test_onboarding_user_blocked_elsewhere(self, client, factory) -> None:
        user = await factory.user(None, UserStatus.ONBOARDING)
        resp = await client.get("/api/v1/devices/me", headers=factory.headers(user))
        assert resp.json()["error"]["code"] == "onboarding_required"


class TestRefreshAndLogout:
    async def test_refresh_rotates_cookie(self, client, oidc, db) -> None:
        await login(client, oidc, identity("r@iitbhilai.ac.in"))
        old = client.cookies.get("refresh_token")
        resp = await refresh(client)
        assert resp.status_code == 200
        assert resp.json()["token_type"] == "bearer" and resp.json()["expires_in"] == 900
        new = client.cookies.get("refresh_token")
        assert new and new != old
        assert await db.scalar(select(func.count()).select_from(RefreshToken)) == 2

    async def test_missing_refresh_cookie(self, client) -> None:
        resp = await refresh(client)
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "refresh_missing"

    async def test_invalid_refresh_cookie(self, client) -> None:
        resp = await refresh_with(client, "garbage")
        assert resp.json()["error"]["code"] == "refresh_invalid"

    async def test_reuse_detection_revokes_family(self, client, oidc, db) -> None:
        await login(client, oidc, identity("reuse@iitbhilai.ac.in"))
        stolen = client.cookies.get("refresh_token")
        assert (await refresh(client)).status_code == 200
        legit = client.cookies.get("refresh_token")

        reuse = await refresh_with(client, stolen)
        assert reuse.status_code == 401
        assert reuse.json()["error"]["code"] == "refresh_reused"

        # The legitimate (latest) token in the same family is now dead too.
        assert (await refresh_with(client, legit)).json()["error"]["code"] == "refresh_reused"
        events = (await db.scalars(select(AuditEvent.event_type))).all()
        assert "REFRESH_TOKEN_REUSE" in events

    async def test_expired_refresh(self, client, oidc, db) -> None:
        await login(client, oidc, identity("exp@iitbhilai.ac.in"))
        row = await db.scalar(select(RefreshToken))
        row.expires_at = row.created_at
        await db.commit()
        resp = await refresh(client)
        assert resp.json()["error"]["code"] == "refresh_expired"

    async def test_logout_revokes(self, client, oidc) -> None:
        await login(client, oidc, identity("out@iitbhilai.ac.in"))
        raw = client.cookies.get("refresh_token")
        resp = await client.post("/api/v1/auth/logout")
        assert resp.status_code == 200
        assert (await refresh_with(client, raw)).status_code == 401

    async def test_logout_without_cookie_is_ok(self, client) -> None:
        assert (await client.post("/api/v1/auth/logout")).status_code == 200


class TestMe:
    async def test_me_returns_permissions(self, client, factory) -> None:
        user, headers = await factory.user_with_headers(Role.STUDENT)
        body = (await client.get("/api/v1/auth/me", headers=headers)).json()
        assert body["id"] == str(user.id)
        assert "attendance:mark" in body["permissions"]
        assert body["has_active_device"] is False
        assert body["devices_used"] == 0

    async def test_me_works_for_any_status(self, client, factory) -> None:
        user = await factory.user(Role.PROFESSOR, UserStatus.PENDING_APPROVAL)
        resp = await client.get("/api/v1/auth/me", headers=factory.headers(user))
        assert resp.status_code == 200
        assert resp.json()["status"] == "PENDING_APPROVAL"

    async def test_me_requires_token(self, client) -> None:
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "missing_token"

    async def test_me_rejects_bad_token(self, client) -> None:
        resp = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "invalid_token"


async def test_jwks_exposes_key(client) -> None:
    keys = (await client.get("/.well-known/jwks.json")).json()["keys"]
    assert keys[0]["kty"] == "RSA" and keys[0]["alg"] == "RS256"


async def test_health(client) -> None:
    body = (await client.get("/health")).json()
    assert body["checks"] == {"db": "ok", "redis": "ok"}

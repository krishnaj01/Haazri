import httpx
import pytest

from common.security.rbac import Role
from common.testing.keys import bearer, make_token
from tests.conftest import echoed


class TestProxying:
    async def test_routes_to_right_upstream(self, client, token) -> None:
        for path, service in [
            ("/api/v1/auth/me", "auth"),
            ("/api/v1/sessions/live", "session"),
            ("/api/v1/academic/offerings", "academic"),
            ("/api/v1/attendance/me", "attendance"),
        ]:
            assert echoed(await client.get(path, headers=token))["service"] == service

    async def test_forwards_method_path_query_body(self, client, token) -> None:
        resp = await client.post(
            "/api/v1/attendance/scan/options?a=1&a=2&b=x", headers=token, json={"qr_token": "abc"}
        )
        body = echoed(resp)
        assert body["method"] == "POST" and body["path"] == "/api/v1/attendance/scan/options"
        assert body["query"] == [["a", "1"], ["a", "2"], ["b", "x"]]
        assert body["body"] == '{"qr_token":"abc"}'

    async def test_forwarded_headers_and_request_id(self, client, token) -> None:
        resp = await client.get("/api/v1/auth/me", headers=token | {"X-Request-ID": "rid-123"})
        headers = echoed(resp)["headers"]
        assert headers["x-request-id"] == "rid-123" and resp.headers["x-request-id"] == "rid-123"
        assert headers["x-forwarded-proto"] == "https" and headers["authorization"].startswith(
            "Bearer "
        )

    async def test_spoofed_identity_headers_stripped(self, client, token) -> None:
        resp = await client.get(
            "/api/v1/auth/me",
            headers=token
            | {
                "X-User-Id": "admin",
                "X-User-Role": "ADMIN",
                "X-Internal-Token": "guess",
                "X-Forwarded-For": "1.2.3.4",
            },
        )
        headers = echoed(resp)["headers"]
        assert "x-user-id" not in headers and "x-user-role" not in headers
        assert "x-internal-token" not in headers
        assert headers["x-forwarded-for"] != "1.2.3.4"

    async def test_multiple_set_cookie_preserved(self, client) -> None:
        resp = await client.get("/api/v1/auth/refresh/set-cookies")
        assert sorted(resp.headers.get_list("set-cookie")) == [
            "a=1; Path=/; SameSite=lax",
            "b=2; Path=/; SameSite=lax",
        ]

    async def test_upstream_errors_pass_through(self, client, token) -> None:
        resp = await client.get("/api/v1/auth/teapot", headers=token)
        assert resp.status_code == 418 and resp.json()["error"]["code"] == "teapot"

    async def test_public_routes_need_no_token(self, client) -> None:
        assert echoed(await client.get("/api/v1/auth/google/login"))["service"] == "auth"


class TestBlocking:
    @pytest.mark.parametrize(
        "path",
        [
            "/internal/users/lookup",
            "/api/v1/internal/x",
            "/api/v1/nope",
            "/api/v1/auth/../internal/x",
        ],
    )
    async def test_unknown_and_internal_paths_404(self, client, token, path) -> None:
        resp = await client.get(path, headers=token)
        assert resp.status_code == 404

    async def test_missing_token(self, client) -> None:
        resp = await client.get("/api/v1/admin/users")
        assert resp.status_code == 401 and resp.json()["error"]["code"] == "missing_token"

    async def test_invalid_token(self, client) -> None:
        resp = await client.get("/api/v1/admin/users", headers={"Authorization": "Bearer nope"})
        assert resp.status_code == 401 and resp.json()["error"]["code"] == "invalid_token"

    async def test_expired_token(self, client) -> None:
        from datetime import timedelta

        expired = bearer(make_token(role=Role.ADMIN, ttl=timedelta(seconds=-10)))
        resp = await client.get("/api/v1/admin/users", headers=expired)
        assert resp.json()["error"]["code"] == "token_expired"


class TestRateLimiting:
    async def test_limit_per_user_and_tier(self, client, app) -> None:
        app.state.routes.tiers["sensitive"] = type(app.state.routes.tiers["sensitive"])(
            limit=3, window=60
        )
        alice, bob = bearer(make_token()), bearer(make_token())
        for i in range(3):
            resp = await client.post("/api/v1/attendance/scan/options", headers=alice, json={})
            assert resp.status_code == 200 and resp.headers["x-ratelimit-remaining"] == str(2 - i)
        blocked = await client.post("/api/v1/attendance/scan/options", headers=alice, json={})
        assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "rate_limited"
        assert int(blocked.headers["retry-after"]) > 0
        # Other users and other tiers are unaffected.
        assert (
            await client.post("/api/v1/attendance/scan/options", headers=bob, json={})
        ).status_code == 200
        assert (await client.get("/api/v1/attendance/me", headers=alice)).status_code == 200

    async def test_anonymous_limited_by_ip(self, client, app) -> None:
        app.state.routes.tiers["auth"] = type(app.state.routes.tiers["auth"])(limit=2, window=60)
        for _ in range(2):
            assert (await client.get("/api/v1/auth/google/login")).status_code == 200
        assert (await client.get("/api/v1/auth/google/login")).status_code == 429

    async def test_window_resets(self, client, app) -> None:
        import time_machine

        app.state.routes.tiers["auth"] = type(app.state.routes.tiers["auth"])(limit=1, window=10)
        with time_machine.travel(1_000_000, tick=False) as traveller:
            assert (await client.get("/api/v1/auth/google/login")).status_code == 200
            assert (await client.get("/api/v1/auth/google/login")).status_code == 429
            traveller.shift(25)
            assert (await client.get("/api/v1/auth/google/login")).status_code == 200

    async def test_fails_open_without_redis(self, client, app) -> None:
        import fakeredis

        from common.ratelimit import RateLimiter

        server = fakeredis.FakeServer()
        server.connected = False
        app.state.limiter = RateLimiter(fakeredis.aioredis.FakeRedis(server=server))
        assert (await client.get("/api/v1/auth/google/login")).status_code == 200


class TestResilience:
    async def test_upstream_down(self, client, app, token) -> None:
        def boom(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused")

        app.state.upstreams["session"] = httpx.AsyncClient(
            transport=httpx.MockTransport(boom), base_url="http://s"
        )
        resp = await client.get("/api/v1/sessions/live", headers=token)
        assert resp.status_code == 503 and resp.json()["error"]["code"] == "upstream_unavailable"

    async def test_upstream_timeout(self, client, app, token) -> None:
        def slow(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("slow")

        app.state.upstreams["session"] = httpx.AsyncClient(
            transport=httpx.MockTransport(slow), base_url="http://s"
        )
        resp = await client.get("/api/v1/sessions/live", headers=token)
        assert resp.status_code == 502 and resp.json()["error"]["code"] == "upstream_timeout"

    async def test_health_aggregates(self, client, app) -> None:
        body = (await client.get("/health")).json()
        assert body["status"] == "ok"
        assert body["checks"] == {
            "auth": "ok",
            "session": "ok",
            "attendance": "ok",
            "academic": "ok",
            "redis": "ok",
        }

    async def test_health_degraded(self, client, app) -> None:
        def boom(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused")

        app.state.upstreams["auth"] = httpx.AsyncClient(
            transport=httpx.MockTransport(boom), base_url="http://a"
        )
        resp = await client.get("/health")
        assert resp.status_code == 503 and resp.json()["checks"]["auth"] == "down"


class TestHeaders:
    async def test_security_headers(self, client, token) -> None:
        resp = await client.get("/api/v1/auth/me", headers=token)
        for h in (
            "x-content-type-options",
            "x-frame-options",
            "content-security-policy",
            "strict-transport-security",
            "referrer-policy",
        ):
            assert h in resp.headers
        assert resp.headers["x-frame-options"] == "DENY"

    async def test_cors_preflight(self, client) -> None:
        resp = await client.options(
            "/api/v1/auth/me",
            headers={
                "Origin": "https://app.test",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert resp.status_code == 200
        assert resp.headers["access-control-allow-origin"] == "https://app.test"
        assert resp.headers["access-control-allow-credentials"] == "true"

    async def test_cors_rejects_other_origins(self, client) -> None:
        resp = await client.options(
            "/api/v1/auth/me",
            headers={"Origin": "https://evil.test", "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in resp.headers


class TestDocs:
    async def test_merged_openapi(self, client) -> None:
        spec = (await client.get("/openapi.json")).json()
        assert set(spec["paths"]) == {
            "/api/v1/auth/thing",
            "/api/v1/session/thing",
            "/api/v1/attendance/thing",
            "/api/v1/academic/thing",
        }
        assert {"AuthModel", "SessionModel", "AttendanceModel"} <= set(
            spec["components"]["schemas"]
        )
        assert spec["paths"]["/api/v1/auth/thing"]["get"]["tags"][0] == "auth"

    async def test_docs_page(self, client) -> None:
        resp = await client.get("/docs")
        assert resp.status_code == 200 and "swagger" in resp.text.lower()
        assert "cdn.jsdelivr.net" in resp.headers["content-security-policy"]

    async def test_openapi_tolerates_down_upstream(self, client, app) -> None:
        def boom(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused")

        app.state.upstreams["auth"] = httpx.AsyncClient(
            transport=httpx.MockTransport(boom), base_url="http://a"
        )
        spec = (await client.get("/openapi.json")).json()
        assert (
            "/api/v1/auth/thing" not in spec["paths"] and "/api/v1/session/thing" in spec["paths"]
        )

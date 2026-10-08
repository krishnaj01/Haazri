from pathlib import Path

import pytest

from app.routing import RouteTable

ROUTES = Path(__file__).parents[1] / "app" / "routes.yaml"
UPSTREAMS = {"auth", "session", "attendance", "academic"}


@pytest.fixture(scope="module")
def table() -> RouteTable:
    return RouteTable.load(ROUTES, UPSTREAMS)


@pytest.mark.parametrize(
    ("path", "upstream", "auth", "tier"),
    [
        ("/api/v1/auth/google/login", "auth", "none", "auth"),
        ("/api/v1/auth/refresh", "auth", "none", "auth"),
        ("/api/v1/auth/me", "auth", "required", "default"),
        ("/api/v1/webauthn/register/options", "auth", "required", "sensitive"),
        ("/api/v1/devices/me", "auth", "required", "default"),
        ("/api/v1/admin/users", "auth", "required", "default"),
        ("/api/v1/academic/courses", "academic", "required", "default"),
        ("/api/v1/academic/imports/students/csv", "academic", "required", "sensitive"),
        ("/api/v1/sessions/123/qr", "session", "required", "default"),
        ("/api/v1/attendance/scan/options", "attendance", "required", "sensitive"),
        ("/api/v1/attendance/me", "attendance", "required", "default"),
    ],
)
def test_longest_prefix_wins(table, path, upstream, auth, tier) -> None:
    route = table.resolve(path)
    assert route and (route.upstream, route.auth, route.tier) == (upstream, auth, tier)


@pytest.mark.parametrize(
    "path",
    [
        "/internal/users/x",
        "/api/v1/internal/x",
        "/api/v1/auth/../internal/x",
        "/api/v1/unknown",
        "/api/v1/courses",
        "/api/v1/authx",
        "/api/v2/auth/me",
        "/",
    ],
)
def test_unroutable(table, path) -> None:
    assert table.resolve(path) is None


def test_websocket_routes_are_separate(table) -> None:
    assert table.resolve("/api/v1/ws/sessions/1") is None
    assert table.resolve("/api/v1/ws/sessions/1", websocket=True).upstream == "session"
    assert table.resolve("/api/v1/auth/me", websocket=True) is None


TIER = "\ntiers: {default: {limit: 1, window: 1}}"


@pytest.mark.parametrize(
    ("yaml_body", "error"),
    [
        (
            "routes: [{prefix: /api/x, upstream: nope, auth: none, tier: default}]" + TIER,
            "unknown upstream",
        ),
        (
            "routes: [{prefix: /api/x, upstream: auth, auth: none, tier: nope}]" + TIER,
            "unknown tier",
        ),
        (
            "routes: [{prefix: /internal, upstream: auth, auth: none, tier: default}]" + TIER,
            "never be exposed",
        ),
    ],
)
def test_invalid_table_rejected(tmp_path, yaml_body, error) -> None:
    f = tmp_path / "routes.yaml"
    f.write_text(yaml_body)
    with pytest.raises(ValueError, match=error):
        RouteTable.load(f, UPSTREAMS)

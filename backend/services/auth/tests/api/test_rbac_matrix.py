"""Every protected route x every role/status: 401 without token, 403 for wrong role/status."""

import uuid

import pytest

from common.security.rbac import Role, UserStatus

U = str(uuid.uuid4())
# (method, path, roles allowed)
ROUTES = [
    ("POST", "/api/v1/webauthn/register/options", {Role.STUDENT}),
    ("GET", "/api/v1/devices/me", {Role.STUDENT}),
    ("GET", "/api/v1/devices/reviewers", {Role.STUDENT}),
    ("POST", "/api/v1/devices/change-request", {Role.STUDENT}),
    ("GET", "/api/v1/devices/change-requests", {Role.PROFESSOR, Role.ADMIN}),
    ("POST", f"/api/v1/devices/change-requests/{U}/approve", {Role.PROFESSOR, Role.ADMIN}),
    ("POST", f"/api/v1/devices/change-requests/{U}/reject", {Role.PROFESSOR, Role.ADMIN}),
    ("GET", f"/api/v1/devices/students/{U}/history", {Role.PROFESSOR, Role.ADMIN}),
    ("POST", f"/api/v1/devices/{U}/revoke", {Role.PROFESSOR, Role.ADMIN}),
    ("POST", "/api/v1/devices/register-window", {Role.PROFESSOR, Role.ADMIN}),
    ("GET", "/api/v1/admin/users", {Role.ADMIN}),
    ("GET", f"/api/v1/admin/users/{U}", {Role.ADMIN}),
    ("POST", f"/api/v1/admin/users/{U}/approve", {Role.ADMIN}),
    ("POST", f"/api/v1/admin/users/{U}/reject", {Role.ADMIN}),
    ("POST", f"/api/v1/admin/users/{U}/suspend", {Role.ADMIN}),
    ("POST", f"/api/v1/admin/users/{U}/reactivate", {Role.ADMIN}),
    ("GET", "/api/v1/admin/stats", {Role.ADMIN}),
    ("GET", "/api/v1/admin/audit", {Role.ADMIN}),
    ("GET", "/api/v1/admin/audit/summary", {Role.ADMIN}),
]


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES)
async def test_requires_authentication(client, method, path, allowed) -> None:
    resp = await client.request(method, path, json={})
    assert resp.status_code == 401


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES)
@pytest.mark.parametrize("role", list(Role))
async def test_role_enforcement(client, factory, method, path, allowed, role) -> None:
    _, headers = await factory.user_with_headers(role)
    resp = await client.request(method, path, headers=headers, json={})
    if role in allowed:
        assert resp.status_code != 403 or resp.json()["error"]["code"] not in (
            "insufficient_permissions",
            "insufficient_role",
        )
    else:
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "insufficient_permissions"


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES)
@pytest.mark.parametrize(
    "status",
    [UserStatus.ONBOARDING, UserStatus.PENDING_APPROVAL, UserStatus.SUSPENDED, UserStatus.REJECTED],
)
async def test_inactive_accounts_blocked(client, factory, method, path, allowed, status) -> None:
    user = await factory.user(Role.ADMIN, status)
    resp = await client.request(method, path, headers=factory.headers(user), json={})
    assert resp.status_code == 403


async def test_expired_token(client, factory, app) -> None:
    from datetime import timedelta

    from common.testing.keys import make_issuer

    user = await factory.user(Role.ADMIN)
    token = make_issuer(ttl=timedelta(seconds=-5)).issue(
        user_id=user.id, email=user.email, role=user.role, status=user.status
    )
    resp = await client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401 and resp.json()["error"]["code"] == "token_expired"


async def test_token_signed_by_other_key(client, factory) -> None:
    from datetime import timedelta

    from common.security.jwt import JWTIssuer, generate_rsa_private_key_pem

    rogue = JWTIssuer(
        generate_rsa_private_key_pem(),
        kid="x",
        issuer="attendance-auth",
        audience="attendance-api",
        ttl=timedelta(minutes=5),
    )
    token = rogue.issue(
        user_id=uuid.uuid4(), email="a@iitbhilai.ac.in", role=Role.ADMIN, status=UserStatus.ACTIVE
    )
    resp = await client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401 and resp.json()["error"]["code"] == "invalid_token"

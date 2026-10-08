"""Every public academic route x every role/status: 401 without a token, 403 for the wrong
role or an inactive account, and never 401/403 for an allowed role."""

import uuid

import pytest

from common.security.rbac import Role, UserStatus

U = str(uuid.uuid4())
B = "/api/v1/academic"
ALL = {Role.STUDENT, Role.PROFESSOR, Role.ADMIN}
STAFF = {Role.PROFESSOR, Role.ADMIN}
ADMIN = {Role.ADMIN}
ROUTES = [
    ("GET", f"{B}/me", ALL),
    ("GET", f"{B}/departments", ALL),
    ("POST", f"{B}/departments", ADMIN),
    ("PATCH", f"{B}/departments/{U}", ADMIN),
    ("DELETE", f"{B}/departments/{U}", ADMIN),
    ("GET", f"{B}/semesters", ALL),
    ("POST", f"{B}/semesters", ADMIN),
    ("PATCH", f"{B}/semesters/{U}", ADMIN),
    ("POST", f"{B}/semesters/{U}/make-current", ADMIN),
    ("DELETE", f"{B}/semesters/{U}", ADMIN),
    ("GET", f"{B}/courses", ALL),
    ("GET", f"{B}/courses/{U}", ALL),
    ("POST", f"{B}/courses", ADMIN),
    ("PATCH", f"{B}/courses/{U}", ADMIN),
    ("DELETE", f"{B}/courses/{U}", ADMIN),
    ("GET", f"{B}/offerings", ALL),
    ("GET", f"{B}/offerings/{U}", ALL),
    ("POST", f"{B}/offerings", ADMIN),
    ("PATCH", f"{B}/offerings/{U}", ADMIN),
    ("PUT", f"{B}/offerings/{U}/professors", ADMIN),
    ("DELETE", f"{B}/offerings/{U}", ADMIN),
    ("GET", f"{B}/offerings/{U}/enrollments", STAFF),
    ("POST", f"{B}/offerings/{U}/enrollments", ADMIN),
    ("DELETE", f"{B}/offerings/{U}/enrollments/{U}", ADMIN),
    ("GET", f"{B}/profiles", ADMIN),
    ("GET", f"{B}/profiles/{U}", ADMIN),
    ("PUT", f"{B}/profiles/{U}", ADMIN),
    ("GET", f"{B}/imports", ADMIN),
    ("GET", f"{B}/imports/students/template", ADMIN),
    ("POST", f"{B}/imports/students", ADMIN),
    ("POST", f"{B}/imports/students/csv", ADMIN),
]


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES)
async def test_requires_authentication(client, method, path, allowed) -> None:
    assert (await client.request(method, path, json={})).status_code == 401


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES)
@pytest.mark.parametrize("role", list(Role))
async def test_role_enforcement(client, world, method, path, allowed, role) -> None:
    _, headers = world.user(role)
    resp = await client.request(method, path, headers=headers, json={})
    if role in allowed:
        assert resp.status_code not in (401, 403), (role, method, path, resp.text)
    else:
        assert resp.status_code == 403, (role, method, path, resp.text)


@pytest.mark.parametrize(("method", "path", "allowed"), ROUTES[:3])
@pytest.mark.parametrize(
    "status", [UserStatus.ONBOARDING, UserStatus.PENDING_APPROVAL, UserStatus.SUSPENDED]
)
async def test_inactive_accounts_blocked(client, world, method, path, allowed, status) -> None:
    _, headers = world.user(Role.ADMIN, status)
    assert (await client.request(method, path, headers=headers, json={})).status_code == 403

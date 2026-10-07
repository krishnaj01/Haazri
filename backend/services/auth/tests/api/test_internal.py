import uuid

from sqlalchemy import select

from app.models import WebAuthnCredential
from common.audit import AuditEvent
from common.security.rbac import Role
from common.testing.webauthn import SoftAuthenticator
from tests.conftest import ORIGIN, register_device

OPTIONS = "/internal/webauthn/assertion/options"
VERIFY = "/internal/webauthn/assertion/verify"


async def _options(client, internal, student_id):  # type: ignore[no-untyped-def]
    resp = await client.post(OPTIONS, headers=internal, json={"student_id": str(student_id)})
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _verify(client, internal, student_id, credential, challenge):  # type: ignore[no-untyped-def]
    return await client.post(
        VERIFY,
        headers=internal,
        json={
            "student_id": str(student_id),
            "credential": credential,
            "expected_challenge": challenge,
        },
    )


class TestInternalGuard:
    async def test_missing_token(self, client) -> None:
        resp = await client.post(OPTIONS, json={"student_id": str(uuid.uuid4())})
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "internal_only"

    async def test_wrong_token(self, client) -> None:
        resp = await client.post(
            OPTIONS, headers={"X-Internal-Token": "nope"}, json={"student_id": str(uuid.uuid4())}
        )
        assert resp.status_code == 403

    async def test_user_jwt_is_not_enough(self, client, factory) -> None:
        _, h = await factory.user_with_headers(Role.ADMIN)
        assert (
            await client.post(OPTIONS, headers=h, json={"student_id": str(uuid.uuid4())})
        ).status_code == 403

    async def test_fails_closed_when_unconfigured(self, client, app, factory) -> None:
        app.state.settings.internal_token = type(app.state.settings.internal_token)("")
        resp = await client.post(
            OPTIONS, headers={"X-Internal-Token": ""}, json={"student_id": str(uuid.uuid4())}
        )
        assert resp.status_code == 503


class TestAssertion:
    async def test_full_assertion(self, client, factory, internal, db) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        body = await _options(client, internal, student.id)
        assert body["options"]["userVerification"] == "required"
        assert body["options"]["allowCredentials"][0]["id"] == auth.credential_id_b64
        resp = await _verify(
            client, internal, student.id, auth.get(body["options"]), body["challenge"]
        )
        assert resp.status_code == 200
        cred = await db.scalar(select(WebAuthnCredential))
        assert resp.json() == {"credential_id": str(cred.id), "sign_count": 1}
        await db.refresh(cred)
        assert cred.last_used_at is not None

    async def test_no_active_device(self, client, factory, internal) -> None:
        student = await factory.user()
        resp = await client.post(OPTIONS, headers=internal, json={"student_id": str(student.id)})
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "no_active_device"

    async def test_other_students_credential(self, client, factory, internal) -> None:
        _, ha = await factory.user_with_headers()
        bob, hb = await factory.user_with_headers()
        alice_auth = await register_device(client, ha)
        await register_device(client, hb)
        body = await _options(client, internal, bob.id)
        body["options"]["allowCredentials"] = []
        resp = await _verify(
            client, internal, bob.id, alice_auth.get(body["options"]), body["challenge"]
        )
        assert resp.json()["error"]["code"] == "credential_mismatch"

    async def test_unknown_credential(self, client, factory, internal) -> None:
        student, h = await factory.user_with_headers()
        await register_device(client, h)
        body = await _options(client, internal, student.id)
        body["options"]["allowCredentials"] = []
        rogue = SoftAuthenticator(origin=ORIGIN)
        resp = await _verify(
            client, internal, student.id, rogue.get(body["options"]), body["challenge"]
        )
        assert resp.json()["error"]["code"] == "credential_mismatch"

    async def test_revoked_credential(self, client, factory, internal) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        body = await _options(client, internal, student.id)
        _, admin_h = await factory.user_with_headers(Role.ADMIN)
        active_id = (await client.get("/api/v1/devices/me", headers=h)).json()["active"]["id"]
        await client.post(
            f"/api/v1/devices/{active_id}/revoke", headers=admin_h, json={"reason": "lost"}
        )
        resp = await _verify(
            client, internal, student.id, auth.get(body["options"]), body["challenge"]
        )
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "credential_revoked"

    async def test_wrong_challenge(self, client, factory, internal) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        body = await _options(client, internal, student.id)
        other = await _options(client, internal, student.id)
        resp = await _verify(
            client, internal, student.id, auth.get(body["options"]), other["challenge"]
        )
        assert resp.json()["error"]["code"] == "webauthn_invalid"

    async def test_uv_flag_required(self, client, factory, internal) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        auth.user_verification = False
        body = await _options(client, internal, student.id)
        resp = await _verify(
            client, internal, student.id, auth.get(body["options"]), body["challenge"]
        )
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "webauthn_invalid"

    async def test_sign_count_regression_flags_clone(self, client, factory, internal, db) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        body = await _options(client, internal, student.id)
        assert (
            await _verify(
                client,
                internal,
                student.id,
                auth.get(body["options"], sign_count=5),
                body["challenge"],
            )
        ).status_code == 200
        body = await _options(client, internal, student.id)
        resp = await _verify(
            client, internal, student.id, auth.get(body["options"], sign_count=3), body["challenge"]
        )
        assert resp.status_code == 403 and resp.json()["error"]["code"] == "clone_suspected"
        assert "CLONE_SUSPECTED" in (await db.scalars(select(AuditEvent.event_type))).all()

    async def test_malformed_assertion(self, client, factory, internal) -> None:
        student, h = await factory.user_with_headers()
        auth = await register_device(client, h)
        body = await _options(client, internal, student.id)
        cred = auth.get(body["options"])
        cred["response"]["authenticatorData"] = "!!!"
        resp = await _verify(client, internal, student.id, cred, body["challenge"])
        assert resp.status_code in (400, 403)


class TestUserLookup:
    async def test_get_and_lookup(self, client, factory, internal) -> None:
        a, b = await factory.user(), await factory.user(Role.PROFESSOR)
        one = await client.get(f"/internal/users/{a.id}", headers=internal)
        assert one.json()["email"] == a.email
        many = await client.post(
            "/internal/users/lookup",
            headers=internal,
            json={"ids": [str(a.id), str(b.id), str(uuid.uuid4())]},
        )
        assert {u["id"] for u in many.json()} == {str(a.id), str(b.id)}
        assert (
            await client.get(f"/internal/users/{uuid.uuid4()}", headers=internal)
        ).status_code == 404

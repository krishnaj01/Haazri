from sqlalchemy import select

from app.models import CredentialStatus, User, WebAuthnCredential
from common.audit import AuditEvent
from common.security.rbac import Role
from common.testing.webauthn import SoftAuthenticator
from tests.conftest import ORIGIN, register_device

OPTIONS = "/api/v1/webauthn/register/options"
VERIFY = "/api/v1/webauthn/register/verify"


async def test_first_device_registration(client, factory, db) -> None:
    user, headers = await factory.user_with_headers()
    opts = (await client.post(OPTIONS, headers=headers)).json()
    assert opts["authenticatorSelection"]["userVerification"] == "required"
    assert opts["authenticatorSelection"]["authenticatorAttachment"] == "platform"
    assert opts["rp"]["id"] == "localhost"

    auth = SoftAuthenticator(origin=ORIGIN)
    resp = await client.post(
        VERIFY, headers=headers, json={"credential": auth.create(opts), "device_label": "Pixel"}
    )
    assert resp.status_code == 201
    assert resp.json()["status"] == "ACTIVE" and resp.json()["device_label"] == "Pixel"

    await db.refresh(user)
    assert user.devices_used == 1
    events = (await db.scalars(select(AuditEvent.event_type))).all()
    assert "DEVICE_REGISTERED" in events
    me = (await client.get("/api/v1/auth/me", headers=headers)).json()
    assert me["has_active_device"] is True


async def test_second_device_blocked_without_window(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    await register_device(client, headers)
    resp = await client.post(OPTIONS, headers=headers)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "registration_not_allowed"


async def test_uv_required(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    opts = (await client.post(OPTIONS, headers=headers)).json()
    auth = SoftAuthenticator(origin=ORIGIN, user_verification=False)
    resp = await client.post(VERIFY, headers=headers, json={"credential": auth.create(opts)})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "webauthn_invalid"


async def test_wrong_origin_rejected(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    opts = (await client.post(OPTIONS, headers=headers)).json()
    auth = SoftAuthenticator(origin="https://evil.example")
    resp = await client.post(VERIFY, headers=headers, json={"credential": auth.create(opts)})
    assert resp.status_code == 400


async def test_wrong_rp_rejected(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    opts = (await client.post(OPTIONS, headers=headers)).json()
    auth = SoftAuthenticator(rp_id="evil.example", origin=ORIGIN)
    resp = await client.post(VERIFY, headers=headers, json={"credential": auth.create(opts)})
    assert resp.status_code == 400


async def test_challenge_single_use_and_expiry(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    resp = await client.post(VERIFY, headers=headers, json={"credential": {}})
    assert resp.json()["error"]["code"] == "challenge_expired"

    opts = (await client.post(OPTIONS, headers=headers)).json()
    cred = SoftAuthenticator(origin=ORIGIN).create(opts)
    assert (
        await client.post(VERIFY, headers=headers, json={"credential": cred})
    ).status_code == 201
    replay = await client.post(VERIFY, headers=headers, json={"credential": cred})
    assert replay.json()["error"]["code"] == "challenge_expired"


async def test_challenge_mismatch(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    opts = (await client.post(OPTIONS, headers=headers)).json()
    opts["challenge"] = "AAAAAAAAAAAAAAAAAAAAAA"
    resp = await client.post(
        VERIFY, headers=headers, json={"credential": SoftAuthenticator(origin=ORIGIN).create(opts)}
    )
    assert resp.status_code == 400


async def test_malformed_credential(client, factory) -> None:
    _, headers = await factory.user_with_headers()
    await client.post(OPTIONS, headers=headers)
    resp = await client.post(VERIFY, headers=headers, json={"credential": {"id": "x"}})
    assert resp.status_code == 400


async def test_duplicate_credential_id_rejected(client, factory) -> None:
    _, h1 = await factory.user_with_headers()
    _, h2 = await factory.user_with_headers()
    auth = SoftAuthenticator(origin=ORIGIN)
    opts1 = (await client.post(OPTIONS, headers=h1)).json()
    assert (
        await client.post(VERIFY, headers=h1, json={"credential": auth.create(opts1)})
    ).status_code == 201
    opts2 = (await client.post(OPTIONS, headers=h2)).json()
    resp = await client.post(VERIFY, headers=h2, json={"credential": auth.create(opts2)})
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "credential_exists"


async def test_only_students_register(client, factory) -> None:
    for role in (Role.PROFESSOR, Role.ADMIN):
        _, headers = await factory.user_with_headers(role)
        resp = await client.post(OPTIONS, headers=headers)
        # Professors lack the permission; admins have it but are not students.
        assert resp.status_code == 403


async def test_one_active_credential_db_constraint(db, factory) -> None:
    """Even a buggy code path cannot create two ACTIVE credentials for one student."""
    import pytest
    from sqlalchemy.exc import IntegrityError

    student: User = await factory.user()
    for i in range(2):
        db.add(
            WebAuthnCredential(
                student_id=student.id,
                credential_id=f"c{i}",
                public_key=b"k",
                status=CredentialStatus.ACTIVE,
            )
        )
    with pytest.raises(IntegrityError):
        await db.commit()
    await db.rollback()

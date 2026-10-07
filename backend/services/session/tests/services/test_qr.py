import pytest

from app.services.qr import QRCodec, QRPhase, SecretBox, new_secret, token_fingerprint
from common.errors import BadRequest


def test_same_bucket_same_token_across_replicas() -> None:
    codec, secret = QRCodec(6), new_secret()
    a, _ = codec.issue(secret=secret, session_id="s", phase=QRPhase.START, now_ms=12_000)
    b, _ = codec.issue(secret=secret, session_id="s", phase=QRPhase.START, now_ms=17_999)
    c, _ = codec.issue(secret=secret, session_id="s", phase=QRPhase.START, now_ms=18_000)
    assert a == b != c


def test_bucket_bounds() -> None:
    _, p = QRCodec(6).issue(secret="k", session_id="s", phase=QRPhase.FINAL, now_ms=13_500)
    assert (p.bucket, p.issued_at_ms, p.expires_at_ms) == (2, 12_000, 18_000)


def test_roundtrip_and_wrong_secret() -> None:
    codec = QRCodec(6)
    token, payload = codec.issue(secret="k1", session_id="s", phase=QRPhase.START, now_ms=1)
    assert codec.verify(token, "k1") == payload
    with pytest.raises(BadRequest):
        codec.verify(token, "k2")


def test_rotation_change_invalidates_derived_times() -> None:
    token, _ = QRCodec(6).issue(secret="k", session_id="s", phase=QRPhase.START, now_ms=1)
    with pytest.raises(BadRequest):
        QRCodec(10).verify(token, "k")


def test_secret_box_roundtrip() -> None:
    box = SecretBox(SecretBox.generate_key())
    sealed = box.seal("hello")
    assert sealed != "hello" and box.open(sealed) == "hello"


def test_fingerprint_stable() -> None:
    assert token_fingerprint("a") == token_fingerprint("a") != token_fingerprint("b")

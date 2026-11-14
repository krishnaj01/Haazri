"""Rotating, signed, *shared* QR tokens.

The token for (session, phase) is a pure function of the time bucket, so every replica
computes the same QR without a rotation job or shared state:

    payload = {sid, ph, b, iat, exp}              (iat/exp are the bucket bounds, ms)
    token   = b64url(json(payload)) "." b64url(HMAC-SHA256(secret, sid|ph|b))

The QR is never consumed globally — validity is judged at the student's `scanned_at`.

Why not a standard TOTP/HOTP library (e.g. pyotp)? The core math is the same family —
HMAC(secret, counter) with the time bucket standing in for HOTP's counter (RFC 4226/6238) —
but TOTP is built to produce a short *numeric* code a human retypes, derived independently
by two parties who both hold the secret. Neither fits here: a scanned QR needs to carry
structured, self-describing data (which session, which phase, the bucket's exact iat/exp)
that a 6-8 digit truncated code has no room for, and only the server ever holds the secret —
it's broadcast one-way to a camera, never re-derived by a device. A TOTP library would give
us the HMAC step we already have in `_sign()` and nothing for the payload it's signing, so
there's nothing to swap in.
"""

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from enum import StrEnum

from cryptography.fernet import Fernet, InvalidToken

from common.errors import BadRequest


class QRPhase(StrEnum):
    START = "START"
    FINAL = "FINAL"


@dataclass(frozen=True, slots=True)
class QRPayload:
    session_id: str
    phase: QRPhase
    bucket: int
    issued_at_ms: int
    expires_at_ms: int


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def new_secret() -> str:
    return secrets.token_hex(32)


class SecretBox:
    """Encrypts per-session QR secrets at rest."""

    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode())

    @staticmethod
    def generate_key() -> str:
        return Fernet.generate_key().decode()

    def seal(self, secret: str) -> str:
        return self._fernet.encrypt(secret.encode()).decode()

    def open(self, sealed: str) -> str:
        try:
            return self._fernet.decrypt(sealed.encode()).decode()
        except InvalidToken as exc:  # pragma: no cover - key misconfiguration
            raise RuntimeError(
                "QR secret could not be decrypted (wrong QR_ENCRYPTION_KEY?)"
            ) from exc


class QRCodec:
    def __init__(self, rotation_seconds: int) -> None:
        self.rotation_ms = rotation_seconds * 1000

    def bucket_at(self, now_ms: int) -> int:
        return now_ms // self.rotation_ms

    @staticmethod
    def _sign(secret: str, session_id: str, phase: QRPhase, bucket: int) -> bytes:
        msg = f"{session_id}|{phase.value}|{bucket}".encode()
        return hmac.new(secret.encode(), msg, hashlib.sha256).digest()

    def issue(
        self, *, secret: str, session_id: str, phase: QRPhase, now_ms: int
    ) -> tuple[str, QRPayload]:
        bucket = self.bucket_at(now_ms)
        payload = QRPayload(
            session_id=session_id,
            phase=phase,
            bucket=bucket,
            issued_at_ms=bucket * self.rotation_ms,
            expires_at_ms=(bucket + 1) * self.rotation_ms,
        )
        body = json.dumps(
            {
                "sid": session_id,
                "ph": phase.value,
                "b": bucket,
                "iat": payload.issued_at_ms,
                "exp": payload.expires_at_ms,
            },
            separators=(",", ":"),
        ).encode()
        token = f"{_b64(body)}.{_b64(self._sign(secret, session_id, phase, bucket))}"
        return token, payload

    @staticmethod
    def peek(token: str) -> QRPayload:
        """Decode without verifying (to find the session whose secret verifies it)."""
        try:
            body_b64, _sig = token.split(".", 1)
            data = json.loads(_unb64(body_b64))
            return QRPayload(
                session_id=str(data["sid"]),
                phase=QRPhase(data["ph"]),
                bucket=int(data["b"]),
                issued_at_ms=int(data["iat"]),
                expires_at_ms=int(data["exp"]),
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise BadRequest("Unrecognised QR code", code="qr_malformed") from exc

    def verify(self, token: str, secret: str) -> QRPayload:
        payload = self.peek(token)
        _, sig_b64 = token.split(".", 1)
        try:
            sig = _unb64(sig_b64)
        except ValueError as exc:
            raise BadRequest("Unrecognised QR code", code="qr_malformed") from exc
        expected = self._sign(secret, payload.session_id, payload.phase, payload.bucket)
        # iat/exp are derived from the bucket, so they must match it exactly.
        consistent = (
            payload.issued_at_ms == payload.bucket * self.rotation_ms
            and payload.expires_at_ms == (payload.bucket + 1) * self.rotation_ms
        )
        if not hmac.compare_digest(sig, expected) or not consistent:
            raise BadRequest("QR code signature is invalid", code="qr_invalid_signature")
        return payload


def token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

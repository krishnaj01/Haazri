import base64
import hashlib

import pytest

from app.services.auth_flow import pkce_pair, safe_next_path


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "/"),
        ("", "/"),
        ("/student", "/student"),
        ("/a?b=c", "/a?b=c"),
        ("//evil.com", "/"),
        ("https://evil.com", "/"),
        ("/\\evil", "/"),
        ("evil", "/"),
    ],
)
def test_safe_next_path(value, expected) -> None:
    assert safe_next_path(value) == expected


def test_pkce_pair_matches_s256() -> None:
    verifier, challenge = pkce_pair()
    expected = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    assert challenge == expected and 43 <= len(verifier) <= 128

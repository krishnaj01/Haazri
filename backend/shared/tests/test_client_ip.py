import pytest

from common.logging import _parse_networks, client_ip

NGINX = _parse_networks(["10.0.0.0/8"])


@pytest.mark.parametrize(
    ("peer", "xff", "trusted", "expected"),
    [
        ("203.0.113.9", None, NGINX, "203.0.113.9"),
        ("203.0.113.9", "1.2.3.4", NGINX, "203.0.113.9"),  # untrusted peer: header ignored
        ("203.0.113.9", "1.2.3.4", (), "203.0.113.9"),  # nothing trusted
        ("10.0.0.5", "198.51.100.7", NGINX, "198.51.100.7"),  # nginx appended the real client
        ("10.0.0.5", "1.2.3.4, 198.51.100.7", NGINX, "198.51.100.7"),  # client-spoofed hop ignored
        ("10.0.0.5", "198.51.100.7, 10.0.0.9", NGINX, "198.51.100.7"),  # chain of trusted proxies
        ("10.0.0.5", "10.0.0.9", NGINX, "10.0.0.9"),  # all hops trusted: left-most
        ("10.0.0.5", "garbage", NGINX, "garbage"),
        (None, "1.2.3.4", NGINX, None),
    ],
)
def test_client_ip(peer, xff, trusted, expected) -> None:
    assert client_ip(peer, xff, trusted) == expected

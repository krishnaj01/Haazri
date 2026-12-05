"""Auth settings derived from the institution section (domains hint, passkey prompt name)."""

from app.core.config import Settings
from common.institution import Institution


def test_google_hint_is_the_domain_or_any_workspace() -> None:
    one = Settings(institution=Institution(email_domains=["college.edu"]))
    many = Settings(institution=Institution(email_domains=["college.edu", "stu.college.edu"]))
    assert one.google_hd_hint == "college.edu"
    assert many.google_hd_hint == "*"


def test_rp_name_defaults_to_the_short_name() -> None:
    inst = Institution(short_name="ABC College")
    assert Settings(institution=inst).rp_name == "Haazri · ABC College"
    assert Settings(institution=inst, webauthn_rp_name="Custom").rp_name == "Custom"


def test_test_login_emails_are_normalised_and_refused_in_prod() -> None:
    import pytest

    s = Settings(test_login_emails=[" Tester@Gmail.com "])
    assert s.is_test_login("tester@gmail.com") and not s.is_test_login("other@gmail.com")
    with pytest.raises(ValueError, match="production"):
        Settings(environment="prod", test_login_emails=["tester@gmail.com"])


def test_no_hd_hint_while_test_logins_are_set() -> None:
    inst = Institution(email_domains=["college.edu"])
    assert Settings(institution=inst, test_login_emails=["t@gmail.com"]).google_hd_hint is None

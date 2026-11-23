import pytest

from modules.platform.domain.login import LoginState, safe_next


def test_pkce_s256_matches_rfc7636_vector():
    login = LoginState("s", "n", "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk", "/")
    assert login.code_challenge == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_new_login_state_is_random():
    a, b = LoginState.new(None), LoginState.new(None)
    assert len({a.oidc_state, b.oidc_state, a.nonce, b.nonce, a.code_verifier, b.code_verifier}) == 6
    assert len(a.code_verifier) >= 43   # RFC 7636 alt sınır


@pytest.mark.parametrize(("raw", "expected"), [
    ("/anahtarlar", "/anahtarlar"),
    ("/a?b=1#c", "/a?b=1#c"),
    (None, "/"),
    ("", "/"),
    ("https://kotu.test", "/"),
    ("//kotu.test/x", "/"),
    ("/\\kotu.test", "/"),
    ("javascript:alert(1)", "/"),
    ("/x\r\nSet-Cookie: a=b", "/"),
    ("/yonlendir?u=https://kotu.test", "/"),
    ("/\t/kotu.test", "/"),                 # Ö8: kontrol karakterleri
    ("/a\x00b", "/"),
    ("/a\x7fb", "/"),
])
def test_safe_next_blocks_open_redirect(raw, expected):
    assert safe_next(raw) == expected


def test_session_absolute_expiry():
    from modules.platform.domain.session import SessionData

    s = SessionData("u", "u@test", True, None, created_at=1000.0)
    assert not s.expired(now=1000.0 + 35999, max_age_s=36000)
    assert s.expired(now=1000.0 + 36000, max_age_s=36000)


def test_legacy_session_without_created_at_is_expired():
    from modules.platform.domain.session import SessionData

    old = SessionData.from_dict({"subject": "u", "email": "e", "email_verified": True, "tenant_id": None})
    assert old.expired(now=1_800_000_000, max_age_s=36000)

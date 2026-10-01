import pytest

from portal_api.domain.login import LoginState, safe_next


def test_pkce_s256_matches_rfc7636_vector():
    login = LoginState("s", "n", "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk", "/")
    assert login.code_challenge == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_new_login_state_is_random():
    a, b = LoginState.new(None), LoginState.new(None)
    assert len({a.state, b.state, a.nonce, b.nonce, a.code_verifier, b.code_verifier}) == 6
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
])
def test_safe_next_blocks_open_redirect(raw, expected):
    assert safe_next(raw) == expected

"""Sandbox ağ izin listesi (ADR-053): alan adı biçimi ve eşleşme."""
import pytest

from modules.sandbox.contract import DomainError, clean_domain, clean_pattern, host_allowed


@pytest.mark.parametrize("raw, clean", [
    ("api.firma.com.tr", "api.firma.com.tr"), ("  API.Firma.com.TR. ", "api.firma.com.tr"),
    ("https://pypi.org/", "pypi.org"), ("*.firma.com.tr", "*.firma.com.tr"), ("bücher.de", "xn--bcher-kva.de"),
])
def test_clean_domain_accepts(raw, clean):
    assert clean_domain(raw) == clean


@pytest.mark.parametrize("raw", [
    "", "localhost", "firma", "10.0.0.1", "::1", "api.firma.com:8443", "https://a.com/x", "user@a.com",
    "a.*.com", "*", "*.com.tr.*", "db.internal", "nas.local", "x.localhost", "1.2.3.4", "-a.com", "a..com",
    "a.123", "x" * 64 + ".com",
])
def test_clean_domain_rejects(raw):
    with pytest.raises(DomainError):
        clean_domain(raw)


def test_host_allowed_exact_and_subdomain_wildcard_only():
    allow = ["pypi.org", "*.firma.com.tr"]
    assert host_allowed("pypi.org", allow) and host_allowed("PyPI.org.", allow)
    assert host_allowed("api.firma.com.tr", allow) and host_allowed("a.b.firma.com.tr", allow)
    assert not host_allowed("firma.com.tr", allow)                 # joker kendisini kapsamaz
    assert not host_allowed("files.pypi.org", allow)               # tam ad alt alanı kapsamaz
    assert not host_allowed("evilfirma.com.tr", allow) and not host_allowed("pypi.org.evil.com", allow)
    assert not host_allowed("", allow) and not host_allowed("pypi.org", [])



def test_open_mode_star_with_blocks_first():
    """IE: açık kipte `*` bütün adlar, `!` önekli engel her şeyden önce (joker kuralı aynı)."""
    open_ = ["*", "!reklam.com", "!*.izci.net"]
    assert host_allowed("pypi.org", open_) and host_allowed("izci.net", open_)      # joker kendisini kapsamaz
    assert not host_allowed("reklam.com", open_) and not host_allowed("a.izci.net", open_)
    assert host_allowed("www.reklam.com", open_)                                   # tam ad alt alanı kapsamaz
    assert not host_allowed("pypi.org", ["!pypi.org", "pypi.org"])               # engel izinden önce
    assert not host_allowed("pypi.org", ["!x.com"])                              # engel tek başına izin değil


@pytest.mark.parametrize("raw, clean", [("*", "*"), ("!Reklam.com", "!reklam.com"), ("!*.izci.net", "!*.izci.net"),
                                        ("pypi.org", "pypi.org")])
def test_clean_pattern(raw, clean):
    assert clean_pattern(raw) == clean


@pytest.mark.parametrize("raw", ["!", "!*", "**", "!localhost", "*.*", "!10.0.0.1"])
def test_clean_pattern_rejects(raw):
    with pytest.raises(DomainError):
        clean_pattern(raw)

"""Gömme alanı (ADR-020): izinli adres, grup, süre, belirteç kuralları."""
import pytest

from apps.portal_api.views.embed import clean_groups, clean_ttl, frame_ancestors, new_token, token_digest
from hisar_core.errors import AppError
from modules.studio.contract import clean_origin, clean_settings


@pytest.mark.parametrize("raw,clean", [
    ("https://IK.Firma.com/", "https://ik.firma.com"),
    ("https://ik.firma.com:8443", "https://ik.firma.com:8443"),
    ("https://*.firma.com", "https://*.firma.com"),
    ("http://localhost:3000", "http://localhost:3000"),
    ("http://ik.example.test", "http://ik.example.test"),
    ("http://app.localhost", "http://app.localhost"),
])
def test_valid_origins(raw, clean):
    assert clean_origin(raw) == clean


@pytest.mark.parametrize("raw", [
    "http://ik.firma.com",                      # düz http yalnızca geliştirme adreslerinde
    "https://ik.firma.com/yol", "https://ik.firma.com?x=1", "https://ik.firma.com#a",
    "https://kullanici:sifre@ik.firma.com", "ftp://ik.firma.com", "javascript:alert(1)",
    "https://*", "https://ik.*.com", "https://ik firma.com", "*", "https://ik.firma.com:99999",
    "https://ik.firma.com'; script-src *",        # CSP başlığına enjeksiyon
])
def test_invalid_origins(raw):
    with pytest.raises(AppError):
        clean_origin(raw)


def test_settings_dedupe_limit_and_enabled_needs_origin():
    assert clean_settings(enabled=True, origins=["https://a.com", "https://A.com/", " "]).origins == ("https://a.com",)
    assert clean_settings(enabled=False, origins=[]).origins == ()
    with pytest.raises(AppError):
        clean_settings(enabled=True, origins=[])
    with pytest.raises(AppError):
        clean_settings(enabled=True, origins=[f"https://a{i}.com" for i in range(11)])


def test_groups_none_is_open_list_is_restricted():
    assert clean_groups(None) == ((), False)
    assert clean_groups([]) == ((), True)                         # boş liste: yalnızca grupsuz koleksiyonlar
    assert clean_groups(["IK", "ik", "yonetim"]) == (("ik", "yonetim"), True)
    with pytest.raises(AppError):
        clean_groups(["İK ekibi"])


def test_ttl_and_tokens():
    assert clean_ttl(None, 900) == 900 and clean_ttl(120, 900) == 120
    for bad in (30, 901):
        with pytest.raises(AppError):
            clean_ttl(bad, 900)
    token = new_token()
    assert token.startswith("hes_") and token != new_token()
    assert token_digest(token) and token_digest(token) == token_digest(token) and token_digest(token) != token
    assert token_digest("sk-anahtar") is None and token_digest("hes_kisa") is None
    assert frame_ancestors(()) == "'none'" and frame_ancestors(("https://a.com",)) == "https://a.com"

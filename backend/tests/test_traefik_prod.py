"""Traefik üretim statik ayarı (infra/traefik/render_prod.py, ADR-035): şablon .env'den eksiksiz üretilir, HTTP
yalnızca yayınlanan HTTPS portuna yönlenir, öndeki cihaza yalnızca verilen adreslerden güvenilir, yerel ayarla
aynı kodlanmış-yol kısıtları her iki girişte de var."""
import importlib.util

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("render_prod", INFRA_DIR / "traefik" / "render_prod.py")
render_prod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render_prod)

TEMPLATE = (INFRA_DIR / "traefik" / "traefik.prod.yml.tmpl").read_text(encoding="utf-8")
LOCAL = yaml.safe_load((INFRA_DIR / "traefik" / "traefik.yml").read_text(encoding="utf-8"))


def _render(**env) -> dict:
    return yaml.safe_load(render_prod.render({"ACME_EMAIL": "bt@bulutpark.com", **env}, TEMPLATE))


def test_defaults_staging_ca_and_redirect_to_443_without_trust():
    cfg = _render()
    acme = cfg["certificatesResolvers"]["le"]["acme"]
    assert acme["caServer"] == render_prod.CA["staging"] and acme["httpChallenge"] == {"entryPoint": "web"}
    web, secure = cfg["entryPoints"]["web"], cfg["entryPoints"]["websecure"]
    assert web["http"]["redirections"]["entryPoint"]["to"] == ":443"
    assert secure["http"]["tls"] == {"certResolver": "le"}
    assert "security-headers@file" in secure["http"]["middlewares"]
    assert "forwardedHeaders" not in web and "proxyProtocol" not in secure      # boş liste: kimseye güvenme
    for ep in (web, secure):                                                   # yereldeki 3. tur Z1 kısıtları
        assert ep["http"]["encodedCharacters"] == LOCAL["entryPoints"]["web"]["http"]["encodedCharacters"]


@pytest.mark.parametrize("mode,key", [("headers", "forwardedHeaders"), ("proxy", "proxyProtocol")])
def test_trusted_proxies_on_both_entrypoints(mode, key):
    cfg = _render(TRUSTED_PROXY_IPS="10.1.1.5, 10.1.2.0/24", TRUSTED_PROXY_MODE=mode, ACME_CA="production")
    for name in ("web", "websecure"):
        assert cfg["entryPoints"][name][key] == {"trustedIPs": ["10.1.1.5", "10.1.2.0/24"]}
    assert cfg["certificatesResolvers"]["le"]["acme"]["caServer"] == render_prod.CA["production"]


@pytest.mark.parametrize("env", [{"ACME_EMAIL": ""}, {"ACME_CA": "test"}, {"TRUSTED_PROXY_IPS": "waf.local"},
                                 {"TRUSTED_PROXY_IPS": "10.0.0.1", "TRUSTED_PROXY_MODE": "x"},
                                 {"PROXY_TLS_PORT": "abc"}])
def test_invalid_settings_are_refused(env):
    with pytest.raises(ValueError):
        render_prod.render({"ACME_EMAIL": "bt@bulutpark.com", **env}, TEMPLATE)


def test_temporary_plain_http_entry_for_waf_only_when_asked_and_trusted():
    """DP (2026-10-16, TL): WAF arka uç SSL'i kapalıyken geçici şifresiz giriş; yalnızca WAF_BACKEND_TLS=false ve
    güvenilen WAF IP'siyle. Normal kipte yok; HTTPS girişi aynı kalır."""
    assert "wafhttp" not in _render(TRUSTED_PROXY_IPS="172.16.225.201")["entryPoints"]
    cfg = _render(TRUSTED_PROXY_IPS="172.16.225.201", WAF_BACKEND_TLS="false")
    waf = cfg["entryPoints"]["wafhttp"]
    assert waf["address"] == ":8081" and "tls" not in waf.get("http", {})
    assert waf["http"]["middlewares"] == ["security-headers@file"]
    assert waf["forwardedHeaders"]["trustedIPs"] == ["172.16.225.201"]
    assert cfg["entryPoints"]["websecure"]["http"]["tls"] == {"certResolver": "le"}
    with pytest.raises(ValueError):
        render_prod.render({"ACME_EMAIL": "bt@bulutpark.com", "WAF_BACKEND_TLS": "false"}, TEMPLATE)

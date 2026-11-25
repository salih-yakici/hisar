"""Tek SSRF denetimi (DZ4 adım 3): `hisar_core.urls.clean_url` iki politikayla — bağlantı (MCP / REST / OAuth) ve
webhook. İki çağıranın bugünkü kabul ve ret örnekleri tek parametreli testte; webhook'un yeni retleri ayrı satırda."""
from __future__ import annotations

import pytest

from hisar_core.errors import AppError
from hisar_core.urls import CONNECTION, UrlPolicy, check_resolved, clean_url

# harness/domain/webhook.py URL_POLICY (eşitliği tests/modules/harness/test_webhook_policy.py denetler)
WEBHOOK = UrlPolicy(allow_query=True, ports=None, max_length=500)

OK = None
# (adres, bağlantı politikasında sonuç, webhook politikasında sonuç); OK = kabul, yoksa hata kodu
CASES = [
    ("https://mcp.firma.com.tr/", OK, OK),
    ("https://api.githubcopilot.com/mcp/", OK, OK),
    ("https://mcp.firma.com:8443/v1/mcp", OK, OK),
    ("https://93.184.216.34/mcp", OK, OK),
    ("https://uygulama.firma.com/hisar?kanal=a", "validation_error", OK),      # sorgu: yalnızca webhook
    ("https://uygulama.firma.com:9443/h", "validation_error", OK),             # port: yalnızca bağlantıda sınır
    ("https://uygulama.firma.com/" + "x" * 320, "validation_error", OK),       # uzunluk: 300 / 500
    ("https://uygulama.firma.com/" + "x" * 480, "validation_error", "validation_error"),
    ("http://mcp.firma.com/", "validation_error", "validation_error"),         # düz http yok
    ("ftp://mcp.firma.com/", "validation_error", "validation_error"),
    ("https://user:pw@mcp.firma.com/", "validation_error", "validation_error"),
    ("https://mcp.firma.com/#parca", "validation_error", "validation_error"),
    ("https://localhost/mcp", "url_not_public", "url_not_public"),
    ("https://postgres/", "url_not_public", "url_not_public"),                 # tek etiketli iç ad
    ("https://host.docker.internal:11434/", "url_not_public", "url_not_public"),   # LiteLLM'in NO_PROXY adı
    ("https://jira.firma.local/", "url_not_public", "url_not_public"),
    ("https://intranet.lan/", "url_not_public", "url_not_public"),
    ("https://10.0.10.21/mcp", "url_not_public", "url_not_public"),
    ("https://169.254.169.254/", "url_not_public", "url_not_public"),
    ("https://[::1]/", "url_not_public", "url_not_public"),
]
# Webhook'un yeni retleri (DZ4 adım 3; docs/03 › Dış sözleşme değişiklikleri): eskiden kabul edilen iç ad son ekleri
WEBHOOK_NEW = ["https://nas.home/h", "https://wiki.intranet/h", "https://erp.corp/h", "https://alici.test/h",
               "https://x.invalid/h", "https://alici.example/h", "https://1.0.0.10.in-addr.arpa/h"]


@pytest.mark.parametrize(("url", "connection", "webhook"), CASES)
def test_one_check_two_policies(url, connection, webhook):
    for policy, expected in ((CONNECTION, connection), (WEBHOOK, webhook)):
        if expected is OK:
            assert clean_url(url, policy=policy) == url
        else:
            with pytest.raises(AppError) as e:
                clean_url(url, policy=policy)
            assert (e.value.code, e.value.status) == (expected, 422), (url, policy)


@pytest.mark.parametrize("url", WEBHOOK_NEW)
def test_webhook_rejects_internal_suffixes_now(url):
    with pytest.raises(AppError) as e:
        clean_url(url, policy=WEBHOOK)
    assert e.value.code == "url_not_public"


def test_dev_host_exception_only_when_configured():
    for policy in (CONNECTION, WEBHOOK):
        assert clean_url("http://mcp-demo:8000/", frozenset({"mcp-demo"}), policy) == "http://mcp-demo:8000/"
        with pytest.raises(AppError):
            clean_url("http://mcp-demo:8000/", policy=policy)


def test_resolution_must_be_public():
    check_resolved(["93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"])
    with pytest.raises(AppError) as e:
        check_resolved([])
    assert e.value.code == "url_unresolvable"
    for bad in (["93.184.216.34", "127.0.0.1"], ["10.1.2.3"], ["fd00::1"]):
        with pytest.raises(AppError) as e:
            check_resolved(bad)
        assert e.value.code == "url_not_public"

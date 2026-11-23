"""Webhook adresi tek SSRF denetiminden kendi politikasıyla geçer (DZ4 adım 3; kurallar tests/core/test_urls.py)."""
from __future__ import annotations

import pytest

from hisar_core.errors import AppError
from hisar_core.urls import UrlPolicy, clean_url
from modules.harness.domain.webhook import URL_POLICY


def test_webhook_policy_keeps_query_any_port_and_500_chars():
    assert UrlPolicy(allow_query=True, ports=None, max_length=500) == URL_POLICY
    assert clean_url("https://uygulama.firma.com:9443/h?k=1", policy=URL_POLICY) == "https://uygulama.firma.com:9443/h?k=1"
    with pytest.raises(AppError) as e:
        clean_url("https://alici.corp/h", policy=URL_POLICY)
    assert e.value.code == "url_not_public"

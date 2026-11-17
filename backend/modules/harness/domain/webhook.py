"""Kurumun webhook ayarı (ADR-048): adres, olaylar, imza sırrı — saf kurallar.

Adres https ve genel ad; kullanıcı bilgisi, parça yok. Geliştirme ana makinesi (MCP_DEV_HOSTS, ör. mcp-demo) düz
http olabilir. Asıl SSRF koruması çıkış vekilinde (iç / özel adres ağ düzeyinde reddedilir); burası erken uyarı.
"""
from __future__ import annotations

import ipaddress
import secrets
from urllib.parse import urlsplit

from hisar_core.errors import AppError

EVENTS = ("run.requires_action", "run.completed", "run.failed")
URL_MAX = 500


def secret_context(webhook_id: object) -> str:
    """İmza sırrının şifreleme bağlamı (SG F1.7): başka webhook'a taşınamaz."""
    return f"webhook:{webhook_id}"


def clean_url(raw: str, dev_hosts: frozenset[str] = frozenset()) -> str:
    url = raw.strip()
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if len(url) > URL_MAX or not host or parts.username or parts.password or parts.fragment:
        raise AppError("validation_error", 422, "Geçerli bir adres gir (ör. https://uygulama.firma.com/hisar)")
    if host in dev_hosts:
        if parts.scheme not in ("http", "https"):
            raise AppError("validation_error", 422, "Adres http(s) olmalı")
        return url
    if parts.scheme != "https":
        raise AppError("validation_error", 422, "Webhook adresi https olmalı")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.endswith((".local", ".internal", ".lan", ".localhost")):
            raise AppError("validation_error", 422, "Webhook adresi genel bir alan adı olmalı") from None
        return url
    if not ip.is_global:
        raise AppError("validation_error", 422, "Webhook adresi iç ya da özel ağda olamaz")
    return url


def clean_events(raw: list[str]) -> tuple[str, ...]:
    events = tuple(dict.fromkeys(e for e in raw if e in EVENTS))
    if not events or len(events) != len(set(raw)):
        raise AppError("validation_error", 422, f"Olaylar: {', '.join(EVENTS)}")
    return events


def new_secret() -> str:
    return "whsec_" + secrets.token_urlsafe(32)

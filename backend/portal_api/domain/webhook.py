"""Kurumun webhook ayarı (ADR-048): adres, olaylar, imza sırrı — saf kurallar.

Adres https ve genel ad; kullanıcı bilgisi, parça yok. Geliştirme ana makinesi (MCP_DEV_HOSTS, ör. mcp-demo) düz
http olabilir. Asıl SSRF koruması çıkış vekilinde (iç / özel adres ağ düzeyinde reddedilir); burası erken uyarı.
"""
from __future__ import annotations

import ipaddress
import secrets
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.errors import AppError

EVENTS = ("run.requires_action", "run.completed", "run.failed")
URL_MAX = 500


@dataclass(frozen=True)
class Webhook:
    id: UUID
    url: str
    events: tuple[str, ...]
    status: str                    # active | suspended
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class Delivery:
    id: UUID
    event: str
    status: str                    # pending | delivered | failed
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None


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

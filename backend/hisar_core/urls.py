"""Dış adres güvenliği (SSRF'ye karşı erken ve anlaşılır hata; asıl engel çıkış vekillerinde): tek denetim
(DZ4 adım 3). MCP / REST / OAuth bağlantı adresi (connections), kurum SSO adresi (platform) ve webhook adresi
(harness) aynı kuralı kullanır; farklılıklar adlı politikadır (`UrlPolicy`). Kodlar modülden bağımsız:
`url_not_public`, `url_unresolvable` (422)."""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from hisar_core.errors import AppError

_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
# Kurum içi ağ adları: vekil zaten reddeder; burada erken ve anlaşılır hata (LiteLLM'in NO_PROXY adları dahil)
_INTERNAL_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".intranet", ".corp", ".test",
                      ".invalid", ".example", ".arpa")
CONNECTION_URL_MAX = 300


@dataclass(frozen=True)
class UrlPolicy:
    """`allow_query`: sorgu serbest mi; `ports`: izinli portlar (None: hepsi); `max_length`: en çok karakter."""

    allow_query: bool
    ports: frozenset[int] | None
    max_length: int


# MCP / REST / OAuth bağlantısı: sorgu yok, 443 / 8443
CONNECTION = UrlPolicy(allow_query=False, ports=frozenset({443, 8443}), max_length=CONNECTION_URL_MAX)


def clean_url(raw: str, dev_hosts: frozenset[str] = frozenset(), policy: UrlPolicy = CONNECTION) -> str:
    """https + genel ad (en az bir nokta, kurum içi son ek yok) ya da genel IP. Yol serbest; kullanıcı bilgisi ve
    parça yok, sorgu ve port politikaya göre. Geliştirme ana makineleri (ör. mcp-demo) düz http olabilir."""
    value = raw.strip()
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        raise AppError("validation_error", 422, "Geçersiz port") from None
    query = bool(parts.query) and not policy.allow_query
    if parts.username or parts.password or query or parts.fragment or not host or len(value) > policy.max_length:
        banned = "kullanıcı bilgisi" if policy.allow_query else "sorgu ve kullanıcı bilgisi"
        raise AppError("validation_error", 422, f"Adres https://alan/yol biçiminde olmalı ({banned} yok)")
    if host in dev_hosts and parts.scheme in ("http", "https"):
        return value
    if parts.scheme != "https":
        raise AppError("validation_error", 422, "Adres https olmalı")
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        ip = None
    if ip is not None:
        if not ip.is_global:
            raise AppError("url_not_public", 422, "Adres genel internetten erişilebilir olmalı (iç adres değil)")
    elif not _HOST.fullmatch(host) or host.endswith(_INTERNAL_SUFFIXES):
        raise AppError("url_not_public", 422, "Adres genel bir alan adı olmalı (ör. mcp.firma.com.tr)")
    if policy.ports is not None and port is not None and port not in policy.ports:
        raise AppError("validation_error", 422, f"Port {' ya da '.join(map(str, sorted(policy.ports)))} olmalı")
    return value


def check_resolved(addresses: list[str]) -> None:
    """Adın çözüldüğü adreslerin hepsi genel olmalı (erken, anlaşılır hata; asıl engel çıkış vekilinde)."""
    if not addresses:
        raise AppError("url_unresolvable", 422, "Alan adı çözülemedi")
    if any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise AppError("url_not_public", 422, "Alan adı iç bir adrese çözülüyor; genel adres gerekli")

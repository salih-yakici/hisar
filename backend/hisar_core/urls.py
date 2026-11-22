"""Dış adres güvenliği (SSRF'ye karşı erken ve anlaşılır hata; asıl engel çıkış vekillerinde): MCP / REST bağlantı
adresi (connections) ve kurum SSO adresi (platform) aynı kuralı kullanır."""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

from hisar_core.errors import AppError

_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
# Kurum içi ağ adları: vekil zaten reddeder; burada erken ve anlaşılır hata (LiteLLM'in NO_PROXY adları dahil)
_INTERNAL_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".intranet", ".corp", ".test",
                      ".invalid", ".example", ".arpa")


def clean_url(raw: str, dev_hosts: frozenset[str] = frozenset()) -> str:
    """https + genel ad (en az bir nokta, kurum içi son ek yok) ya da genel IP. Yol serbest; sorgu,
    kullanıcı bilgisi, parça yok. Geliştirme ana makineleri (ör. mcp-demo) düz http olabilir."""
    value = raw.strip()
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        raise AppError("validation_error", 422, "Geçersiz port") from None
    if parts.username or parts.password or parts.query or parts.fragment or not host or len(value) > 300:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise AppError("validation_error", 422,
                       "Adres https://alan/yol biçiminde olmalı (sorgu ve kullanıcı bilgisi yok)")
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
            raise AppError("mcp_url_not_public", 422, "Adres genel internetten erişilebilir olmalı (iç adres değil)")
    elif not _HOST.fullmatch(host) or host.endswith(_INTERNAL_SUFFIXES):
        raise AppError("mcp_url_not_public", 422, "Adres genel bir alan adı olmalı (ör. mcp.firma.com.tr)")
    if port is not None and port not in (443, 8443):
        raise AppError("validation_error", 422, "Port 443 ya da 8443 olmalı")
    return value


def check_resolved(addresses: list[str]) -> None:
    """Adın çözüldüğü adreslerin hepsi genel olmalı (erken, anlaşılır hata; asıl engel çıkış vekilinde)."""
    if not addresses:
        raise AppError("mcp_url_unresolvable", 422, "Alan adı çözülemedi")
    if any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise AppError("mcp_url_not_public", 422, "Alan adı iç bir adrese çözülüyor; genel adres gerekli")

"""Sandbox ağ çıkışı (ADR-053): oturum belirteci ve vekil kuralları. IO yok: test edilebilir.

Belirteç = base64url(JSON {d: izinli alanlar, e: bitiş (unix), t: kiracı izi}) + "." + HMAC-SHA256. sandbox-service
oturum açarken üretir, konteynere vekil adresinin kullanıcı parolası olarak verilir (HTTPS_PROXY). Vekil
(sandbox-egress) yalnızca imzayı ve süreyi denetler; durum tutmaz, sandbox-service'e sormaz. Belirteç yalnızca kendi
oturumunun iznini taşır: konteyner onu okuyabilir ama başka bir izin üretemez.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import ipaddress
import json
from dataclasses import dataclass
from typing import Any, TypeGuard

PROXY_USER = "hisar"
HTTPS_PORT = 443
HEADER_BUDGET = 24 * 1024     # IE: belirteçli Proxy-Authorization başlığının üst sınırı (vekilin HEAD_MAX'ı 32 KiB)


@dataclass(frozen=True)
class Grant:
    domains: tuple[str, ...]
    expires: int
    tenant_hint: str


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(secret: str, domains: list[str] | tuple[str, ...], expires: int, tenant_hint: str) -> str:
    body = _b64(json.dumps({"d": list(domains), "e": int(expires), "t": tenant_hint},
                           separators=(",", ":")).encode())
    mac = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{_b64(mac)}"


def header_size(domains: list[str] | tuple[str, ...]) -> int:
    """İzin listesinin vekile giden `Proxy-Authorization` başlığındaki boyutu (bayt). İmza, süre ve kiracı izi sabit
    uzunlukta; liste kaydedilmeden önce bütçeyle (HEADER_BUDGET) karşılaştırılır."""
    token = sign("-", domains, 10**10, "0" * 8)
    return len("Proxy-Authorization: Basic \r\n") + len(base64.b64encode(f"{PROXY_USER}:{token}".encode()))


def _is_object(value: object) -> TypeGuard[dict[str, Any]]:
    """Belirteç gövdesi (imza doğrulandıktan sonra çözülmüş JSON); alanlar aşağıda tek tek denetlenir."""
    return isinstance(value, dict)


def verify(secret: str, token: str, now: float) -> Grant | None:
    body, _, mac = (token or "").partition(".")
    if not body or not mac:
        return None
    expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    try:
        if not hmac.compare_digest(expected, _unb64(mac)):
            return None
        data = json.loads(_unb64(body))
    except (ValueError, binascii.Error):
        return None
    if not _is_object(data) or not isinstance(data.get("d"), list) or int(data.get("e", 0)) < now:
        return None
    return Grant(tuple(str(x) for x in data["d"]), int(data["e"]), str(data.get("t", "")))


def proxy_token(header: str | None) -> str | None:
    """`Proxy-Authorization: Basic base64(hisar:<belirteç>)` → belirteç."""
    if not header:
        return None
    scheme, _, value = header.strip().partition(" ")
    if scheme.lower() != "basic":
        return None
    try:
        user, _, password = base64.b64decode(value.strip(), validate=True).decode().partition(":")
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None
    return password if user == PROXY_USER and password else None


REQUEST_LINE_PARTS = 3      # yöntem, hedef, sürüm


def connect_target(request_line: str) -> tuple[str, int] | None:
    """`CONNECT host:443 HTTP/1.1` → (host, port). Başka yöntem ya da biçim → None."""
    parts = request_line.strip().split(" ")
    if len(parts) != REQUEST_LINE_PARTS or parts[0] != "CONNECT" or not parts[2].startswith("HTTP/1."):
        return None
    host, sep, port = parts[1].rpartition(":")
    if not sep or not port.isdigit() or not host or host.startswith("["):
        return None
    return host.lower(), int(port)


def public_address(addr: str) -> bool:
    """Bağlanılacak adres genel internette mi: özel, döngü, bağlantı-yerel (bulut metadata), CGNAT, çoklu yayın,
    ayrılmış ve IPv4 gömen IPv6 önekleri (NAT64, 6to4, Teredo) reddedilir — mcp-egress kurallarıyla aynı."""
    try:
        ip = ipaddress.ip_address(addr.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return public_address(str(ip.ipv4_mapped))
        if any(ip in ipaddress.ip_network(n) for n in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32")):
            return False
    return ip.is_global and not ip.is_multicast

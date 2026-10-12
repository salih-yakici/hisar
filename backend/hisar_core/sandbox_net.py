"""Sandbox ağ izin listesi (ADR-053): alan adı biçimi ve eşleşme. Saf; portal-api (kayıt) ve sandbox-egress
(vekil) aynı kuralı kullanır.

- Alan adı: küçük harf, IDNA (ASCII), en az iki etiket, IP / port / yol / kullanıcı yok.
- Joker yalnızca en solda ve alt alan için: `*.firma.com.tr` → `api.firma.com.tr`, `a.b.firma.com.tr`; kendisi
  (`firma.com.tr`) DEĞİL — ayrıca eklenir.
- İç adlar reddedilir: tek etiket, `localhost`, `.local`, `.internal`, `.localhost`, `.lan`, `.home.arpa`, `.arpa`.
"""
from __future__ import annotations

import ipaddress
import re

MAX_DOMAIN = 253
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_INTERNAL_SUFFIXES = ("localhost", "local", "internal", "lan", "home.arpa", "arpa", "intranet", "corp")


class DomainError(ValueError):
    pass


def clean_domain(raw: str) -> str:
    """Kullanıcı girdisi → saklanacak biçim. Geçersizse DomainError (Türkçe neden)."""
    value = (raw or "").strip().lower().rstrip(".")
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix):].rstrip("/")
    if not value:
        raise DomainError("Alan adı boş olamaz")
    if any(c in value for c in "/:@?#[] \t"):
        raise DomainError("Yalnızca alan adı yaz (yol, port ya da kullanıcı olmadan)")
    wildcard = value.startswith("*.")
    host = value[2:] if wildcard else value
    if "*" in host:
        raise DomainError("Joker yalnızca en solda olabilir: *.firma.com.tr")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise DomainError("IP adresi eklenemez; alan adı yaz")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise DomainError("Alan adı geçersiz") from None
    labels = host.split(".")
    if len(labels) < 2 or not all(_LABEL.match(x) for x in labels) or labels[-1].isdigit():
        raise DomainError("Alan adı geçersiz (ör. api.firma.com.tr)")
    if len(host) > MAX_DOMAIN:
        raise DomainError("Alan adı çok uzun")
    if any(host == s or host.endswith("." + s) for s in _INTERNAL_SUFFIXES):
        raise DomainError("İç ağ adları eklenemez")
    return ("*." if wildcard else "") + host


def host_allowed(host: str, patterns: list[str] | tuple[str, ...]) -> bool:
    """CONNECT hedefindeki ad izin listesinde mi (büyük / küçük harf ve sondaki nokta önemsiz)."""
    name = (host or "").strip().lower().rstrip(".")
    if not name:
        return False
    try:
        name = name.encode("idna").decode("ascii")
    except UnicodeError:
        return False
    for pattern in patterns:
        if pattern.startswith("*."):
            if name.endswith(pattern[1:]) and len(name) > len(pattern) - 1:
                return True
        elif name == pattern:
            return True
    return False

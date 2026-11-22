#!/usr/bin/env python3
"""traefik.prod.yml.tmpl + .env → traefik.prod.yml (ADR-035). `make traefik-config`.

.env:
  ACME_EMAIL          Let's Encrypt hesabı (süre dolumu uyarıları buraya)
  ACME_CA             staging (varsayılan; önce bununla dene) | production
  TRUSTED_PROXY_IPS   öndeki WAF / yük dengeleyicinin iç adresleri (virgülle IP ya da CIDR); boş = kimseye güvenme
  TRUSTED_PROXY_MODE  headers (WAF TLS'i açıp HTTP(S) iletir: X-Forwarded-For) | proxy (L4 geçiş: PROXY protokolü)
  PROXY_TLS_PORT      dışarı yayınlanan HTTPS portu (üretimde 443): HTTP buraya yönlendirilir
  WAF_BACKEND_TLS     false: GEÇİCİ — WAF 443'e şifresiz HTTP ile bağlanıyor (arka uç SSL'i kapalı). `wafhttp`
                      girişi açılır (TLS yok, yalnızca TRUSTED_PROXY_IPS'e güvenir); .env'de TRAEFIK_ENTRYPOINT=wafhttp,
                      PROXY_TLS_TARGET=8081. WAF SSL'i açınca satır silinir (DP, 2026-10-16)

Yalnızca standart kütüphane: sunucuda backend kurulmadan çalışır.
"""
from __future__ import annotations

import ipaddress
import re
import sys
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
CA = {
    "staging": "https://acme-staging-v02.api.letsencrypt.org/directory",
    "production": "https://acme-v02.api.letsencrypt.org/directory",
}
MODES = {"headers": "forwardedHeaders", "proxy": "proxyProtocol"}
_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(\S*)")
_EMAIL = re.compile(r"^[^@\s\"]+@[^@\s\"]+\.[a-z]{2,}$", re.I)


def read_env(path: Path) -> dict[str, str]:
    return {m.group(1): m.group(2) for line in path.read_text(encoding="utf-8").splitlines()
            if (m := _LINE.match(line))}


def trusted_block(ips: str, mode: str) -> str:
    """Giriş noktasına eklenecek güven bloğu (4 boşluk girinti); IP yoksa boş."""
    nets = [p.strip() for p in ips.split(",") if p.strip()]
    if not nets:
        return ""
    for n in nets:
        ipaddress.ip_network(n, strict=False)          # geçersizse ValueError
    if mode not in MODES:
        raise ValueError(f"TRUSTED_PROXY_MODE headers ya da proxy olmalı (verilen: {mode!r})")
    items = ", ".join(f'"{n}"' for n in nets)
    return f"    {MODES[mode]}:\n      trustedIPs: [{items}]"


def waf_http_block(env: dict[str, str], trusted: str) -> str:
    """WAF arka uç SSL'i kapalıyken (geçici) şifresiz giriş; güvenilen WAF yoksa açılmaz."""
    if (env.get("WAF_BACKEND_TLS", "true") or "true").lower() != "false":
        return ""
    if not trusted:
        raise ValueError("WAF_BACKEND_TLS=false yalnızca TRUSTED_PROXY_IPS ile (443 yalnızca WAF'a açık kalsın)")
    return ("  wafhttp:\n    address: \":8081\"          # GEÇİCİ: WAF → 443 şifresiz (arka uç SSL'i kapalı)\n"
            "    http:\n      middlewares: [security-headers@file]\n" + trusted)


def render(env: dict[str, str], template: str) -> str:
    email = env.get("ACME_EMAIL", "")
    if not _EMAIL.match(email):
        raise ValueError("ACME_EMAIL geçerli bir e-posta olmalı (Let's Encrypt hesabı)")
    ca = env.get("ACME_CA", "staging") or "staging"
    if ca not in CA:
        raise ValueError(f"ACME_CA staging ya da production olmalı (verilen: {ca!r})")
    block = trusted_block(env.get("TRUSTED_PROXY_IPS", ""), env.get("TRUSTED_PROXY_MODE", "headers") or "headers")
    port = env.get("PROXY_TLS_PORT", "443") or "443"
    if not port.isdigit() or not 0 < int(port) < 65536:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise ValueError(f"PROXY_TLS_PORT geçerli bir port olmalı (verilen: {port!r})")
    return Template(template).substitute(acme_email=email, ca_server=CA[ca], trusted=block, https_port=port,
                                         waf_http=waf_http_block(env, block))


def main() -> int:
    env = read_env(HERE.parent / ".env")
    try:
        out = render(env, (HERE / "traefik.prod.yml.tmpl").read_text(encoding="utf-8"))
    except ValueError as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 1
    (HERE / "traefik.prod.yml").write_text(out, encoding="utf-8")
    ca = env.get("ACME_CA", "staging") or "staging"
    print(f">> traefik/traefik.prod.yml yazıldı (Let's Encrypt: {ca}"
          f"{'' if env.get('TRUSTED_PROXY_IPS') else '; öndeki cihaza güven YOK'})")
    if ca == "staging":
        print("   Not: staging sertifikası tarayıcıda güvenilmez görünür; deneme bitince ACME_CA=production.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

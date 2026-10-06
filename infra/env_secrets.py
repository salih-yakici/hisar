#!/usr/bin/env python3
"""`.env` sırları (güvenlik incelemesi 2026-10): `.env.example`'daki `degistir` yer tutucuları.

  python3 env_secrets.py init    # .env yoksa .env.example'dan kurar, her yer tutucuya rastgele değer
  python3 env_secrets.py check   # .env'de yer tutucu kaldıysa ANAHTAR ADLARINI yazar, çıkış 1 (değer yazılmaz);
                                 # HISAR_ENV yerel değilse güvenli çerez ayarlarını da zorlar

Önek korunur (sk-, pk-lf-, sk-lf-: LiteLLM/Langfuse biçimi). Bağlantı dizelerindeki parola aynı kullanıcının
parola değişkeninden alınır; eşlemesi olmayan bağlantı dizesi hata verir (sessizce tutarsız .env üretilmez).
Yalnızca standart kütüphane: sunucuda uv/backend kurulmadan çalışır. Dosya izni 600.
"""
from __future__ import annotations

import os
import re
import secrets
import sys
from pathlib import Path

PLACEHOLDER = "degistir"
HERE = Path(__file__).resolve().parent
# Bağlantı dizesindeki kullanıcı → parolasını taşıyan değişken
DSN_USERS = {
    "hisar_app": "HISAR_APP_PASSWORD",
    "hisar_owner": "HISAR_OWNER_PASSWORD",
    "hisar_ops": "HISAR_OPS_PASSWORD",
    "litellm_user": "LITELLM_DB_PASSWORD",
    "langfuse_user": "LANGFUSE_DB_PASSWORD",
    "portal": "REDIS_PORTAL_PASSWORD",
}
_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(\S*)(.*)$")
_DSN = re.compile(r"^[a-z][a-z0-9+.\-]*://([^:/@\s]+):" + PLACEHOLDER + "@")


def placeholders(text: str) -> list[str]:
    return [m.group(1) for line in text.splitlines() if (m := _LINE.match(line)) and PLACEHOLDER in m.group(2)]


# Sunucuda (HISAR_ENV yerel değilse) https zorunlu: çerezler yalnızca TLS ile gider (3. tur Ö9)
SECURE_IN_PRODUCTION = ("SESSION_COOKIE_SECURE", "GRAFANA_COOKIE_SECURE")


def production_problems(values: dict[str, str]) -> list[str]:
    if values.get("HISAR_ENV", "local") == "local":
        return []
    on = lambda k: values.get(k, "").lower() == "true"          # noqa: E731
    problems = [k for k in SECURE_IN_PRODUCTION if not on(k)]
    # E-posta (davet, onay, alarm) bağlantı ve kişisel veri taşır: sunucuda TLS (1. tur Ö10)
    if not (on("SMTP_STARTTLS") or on("SMTP_SSL")):
        problems.append("SMTP_STARTTLS ya da SMTP_SSL")
    if not on("ALERT_SMTP_TLS"):
        problems.append("ALERT_SMTP_TLS")
    if on("SMTP_AUTH") and not (values.get("SMTP_USER") and values.get("SMTP_PASSWORD")):
        problems.append("SMTP_USER ve SMTP_PASSWORD (SMTP_AUTH=true)")
    return problems


def fill(text: str) -> str:
    lines = text.splitlines(keepends=True)
    values: dict[str, str] = {}
    for i, line in enumerate(lines):                        # 1. tur: düz sırlar
        m = _LINE.match(line)
        if not m or PLACEHOLDER not in m.group(2) or "://" in m.group(2):
            continue
        key, value, rest = m.groups()
        values[key] = value.replace(PLACEHOLDER, secrets.token_hex(32))   # 64 hex: Langfuse şifreleme anahtarı biçimi
        lines[i] = f"{key}={values[key]}{rest}" + ("\n" if line.endswith("\n") else "")
    for i, line in enumerate(lines):                        # 2. tur: bağlantı dizeleri
        m = _LINE.match(line)
        if not m or PLACEHOLDER not in m.group(2):
            continue
        key, value, rest = m.groups()
        dsn = _DSN.match(value)
        source = DSN_USERS.get(dsn.group(1)) if dsn else None
        if source is None or source not in values:
            raise SystemExit(f"{key}: bağlantı dizesinin parola kaynağı bilinmiyor (env_secrets.py DSN_USERS)")
        lines[i] = f"{key}={value.replace(PLACEHOLDER, values[source], 1)}{rest}" + ("\n" if line.endswith("\n") else "")
    return "".join(lines)


def main(argv: list[str]) -> int:
    env, example = HERE / ".env", HERE / ".env.example"
    command = argv[1] if len(argv) > 1 else ""
    if command == "init":
        if env.exists():
            print(">> .env zaten var; dokunulmadı")
            return 0
        old = os.umask(0o077)
        try:
            env.write_text(fill(example.read_text(encoding="utf-8")), encoding="utf-8")
        finally:
            os.umask(old)
        env.chmod(0o600)
        print(">> .env oluşturuldu: sırlar rastgele (izin 600). Alan adı, SMTP ve GPU değerlerini gözden geçir.")
        return 0
    if command == "check":
        if not env.exists():
            print("HATA: .env yok (make init)", file=sys.stderr)
            return 1
        left = placeholders(env.read_text(encoding="utf-8"))
        if left:
            print(f"HATA: .env içinde '{PLACEHOLDER}' yer tutucusu kaldı: {', '.join(left)}", file=sys.stderr)
            print("  Yeni kurulumda: .env'i kaldırıp 'make init'. Var olan kurulumda: değerleri elle değiştir.",
                  file=sys.stderr)
            return 1
        values = {m.group(1): m.group(2) for line in env.read_text(encoding="utf-8").splitlines()
                  if (m := _LINE.match(line))}
        insecure = production_problems(values)
        if insecure:
            print(f"HATA: HISAR_ENV={values.get('HISAR_ENV')} için ayarlanmalı: {', '.join(insecure)}",
                  file=sys.stderr)
            return 1
        if env.stat().st_mode & 0o077:
            env.chmod(0o600)
            print(">> .env izni 600 yapıldı (yalnızca sahibi okur)")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

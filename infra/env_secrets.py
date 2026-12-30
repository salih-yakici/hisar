#!/usr/bin/env python3
"""`.env` sırları (güvenlik incelemesi 2026-10): `.env.example`'daki `degistir` yer tutucuları.

  python3 env_secrets.py init    # .env yoksa .env.example'dan kurar, her yer tutucuya rastgele değer
  python3 env_secrets.py sync    # var olan .env'e örnekte olup .env'de olmayan sırları rastgele değerle ekler
                                 # (yeni servis sırrı; var olan değerlere dokunmaz, değer yazılmaz)
  python3 env_secrets.py check   # .env'de yer tutucu kaldıysa ya da örnekteki bir sır eksikse ANAHTAR ADLARINI yazar,
                                 # çıkış 1 (değer yazılmaz);
                                 # HISAR_ENV staging/prod ise üretim ayarlarını da zorlar (ADR-035), kasa kimliği
                                 # dosyaları dahil (uygulama hedefleri: up-app, up-app-nobuild, up-all);
                                 # local ve test (VLAN'da TLS'siz deneme) serbest
  python3 env_secrets.py check-core  # check ile aynı, kasa kimliği dosyaları hariç (çekirdek hedefleri: up, up-obs,
                                     # up-mon kimlik dosyası bağlamaz; kimlikleri kasa kurulumu yazar)

Önek korunur (sk-, pk-lf-, sk-lf-: LiteLLM/Langfuse biçimi). Bağlantı dizelerindeki parola aynı kullanıcının
parola değişkeninden alınır; eşlemesi olmayan bağlantı dizesi hata verir (sessizce tutarsız .env üretilmez).
Yalnızca standart kütüphane: sunucuda uv/backend kurulmadan çalışır. Dosya izni 600.
"""
from __future__ import annotations

import ipaddress
import os
import re
import secrets
import sys
from pathlib import Path

PLACEHOLDER = "degistir"
HERE = Path(__file__).resolve().parent
# Bağlantı dizesindeki kullanıcı → parolasını taşıyan değişken
DSN_USERS = {
    "hisar_owner": "HISAR_OWNER_PASSWORD",
    "hisar_ops": "HISAR_OPS_PASSWORD",
    "litellm_user": "LITELLM_DB_PASSWORD",
    "langfuse_user": "LANGFUSE_DB_PASSWORD",
    "portal": "REDIS_PORTAL_PASSWORD",
}
_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)=(\S*)(.*)$")
_DSN = re.compile(r"^[a-z][a-z0-9+.\-]*://([^:/@\s]+):" + PLACEHOLDER + "@")


_SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|PASSPHRASE|SALT|_KEY$|_KEYS$|MASTER")


def placeholders(text: str) -> list[str]:
    return [m.group(1) for line in text.splitlines() if (m := _LINE.match(line)) and PLACEHOLDER in m.group(2)]


# Sunucuda https zorunlu: çerezler yalnızca TLS ile gider (3. tur Ö9)
SECURE_IN_PRODUCTION = ("SESSION_COOKIE_SECURE", "GRAFANA_COOKIE_SECURE")
# TLS'siz ortamlar: yerel geliştirme ve VLAN'da deneme (docs/08). Diğer her değer (staging, prod) sıkı denetlenir
RELAXED_ENVS = ("local", "test")
ORIGINS = ("PORTAL_ORIGIN", "API_ORIGIN", "OPS_ORIGIN", "KC_HOSTNAME")
DEV_ONLY = ("MCP_DEV_HOSTS", "SSO_DEV_HOSTS", "SSO_DEV_DOMAINS")


_APPROLE = re.compile(r"^\s+file:\s*\./secrets/approle/([\w.-]+)\.json\s*(?:#.*)?$", re.M)


def missing_approles(compose: str, root: Path = HERE) -> list[str]:
    """Compose'un kasa kimliği dosyalarından (`secrets: approle-*`) diskte olmayanlar (`make bao-bootstrap` yazar)."""
    return [name for name in _APPROLE.findall(compose)
            if not (root / "secrets" / "approle" / f"{name}.json").is_file()]


def _vault_problems(approles_missing: list[str]) -> list[str]:
    return [f"kasa kimliği yok: {', '.join(approles_missing)} (make bao-bootstrap)"] if approles_missing else []


def _on(values: dict[str, str], key: str) -> bool:
    return values.get(key, "").lower() == "true"


def production_problems(values: dict[str, str], approles_missing: list[str] | None = None) -> list[str]:
    """`approles_missing`: kasa kimliği yazılmamış servisler. Kasasız üretim yok (ANAYASA §7.16, DZ3 A5): süreç
    açılışta (`hisar_core.crypto.make_crypto`) aynı ölçütle durur; burada kurulum öncesi yakalanır."""
    if values.get("HISAR_ENV", "local") in RELAXED_ENVS:
        return []
    problems = [k for k in SECURE_IN_PRODUCTION if not _on(values, k)] + _vault_problems(approles_missing or [])
    # TLS Traefik'te (ADR-035): dış adresler https, üretim statik ayarı, Keycloak üretim kipi
    problems += [f"{k}=https://…" for k in ORIGINS if not values.get(k, "").startswith("https://")]
    # GEÇİCİ (DP, 2026-10-16): WAF arka uç SSL'i kapalıyken wafhttp — yalnızca güvenilen WAF tanımlıysa
    waf_http = (values.get("WAF_BACKEND_TLS", "true").lower() == "false" and values.get("TRUSTED_PROXY_IPS")
                and values.get("TRAEFIK_ENTRYPOINT") == "wafhttp")
    if values.get("TRAEFIK_STATIC") != "traefik.prod.yml" or not (
            values.get("TRAEFIK_ENTRYPOINT") == "websecure" or waf_http):
        problems.append("TRAEFIK_STATIC=traefik.prod.yml ve TRAEFIK_ENTRYPOINT=websecure (make traefik-config)")
    if values.get("KC_COMMAND") != "start":
        problems.append("KC_COMMAND=start")
    if not values.get("ACME_EMAIL"):
        problems.append("ACME_EMAIL")
    # Geliştirme servisleri ve kaçış yolları kapalı: mailpit / mcp-demo, DNS kanıtsız SSO, http MCP
    if "dev" in values.get("COMPOSE_PROFILES", "").split(","):
        problems.append("COMPOSE_PROFILES içinde dev olmamalı")
    problems += [f"{k} boş olmalı" for k in DEV_ONLY if values.get(k)]
    # Kod çalıştırma sunucuda yalnızca gVisor ile (ADR-042, M1: kümenin RuntimeClass'ı); runc yalnızca yerelde.
    # Kapalıyken (SANDBOX_ENABLED=false, DP K1 b) ajan sandbox'a bağlanmaz: gVisor şartı açılınca aranır
    if values.get("SANDBOX_ENABLED", "true").lower() != "false" and values.get("SANDBOX_RUNTIME_CLASS") != "gvisor":
        problems.append("SANDBOX_RUNTIME_CLASS=gvisor")
    # GPU sunucusunda arama yeniden sıralayıcıyla (RR, docs/06 › Arama 5. adım); none yalnızca yerelde (Ollama)
    if values.get("MODEL_BACKEND") == "vllm" and values.get("RERANKER") != "litellm":
        problems.append("RERANKER=litellm")
    # Yedek müşteri verisi taşır: şifresiz yedek sunucuda yok (KVKK, docs/08 › Yedekleme)
    if not values.get("BACKUP_PASSPHRASE"):
        problems.append("BACKUP_PASSPHRASE")
    # E-posta (davet, onay, alarm) bağlantı ve kişisel veri taşır: sunucuda TLS (1. tur Ö10)
    if not (_on(values, "SMTP_STARTTLS") or _on(values, "SMTP_SSL")):
        problems.append("SMTP_STARTTLS ya da SMTP_SSL")
    if not _on(values, "ALERT_SMTP_TLS"):
        problems.append("ALERT_SMTP_TLS")
    if _on(values, "SMTP_AUTH") and not (values.get("SMTP_USER") and values.get("SMTP_PASSWORD")):
        problems.append("SMTP_USER ve SMTP_PASSWORD (SMTP_AUTH=true)")
    return problems


_IPV4 = re.compile(r"[0-9]{1,3}(\.[0-9]{1,3}){3}")
_IPV4_NET = re.compile(r"[0-9]{1,3}(\.[0-9]{1,3}){3}(/[0-9]{1,2})?")


def telephony_problems(values: dict[str, str]) -> list[str]:
    """Telefon profili (TEL, ADR-106; her ortamda): açıkken izin listesi boş olamaz (SIP / RTP herkese açılmaz, T2)
    ve her girdi IPv4 adres / ağ olmalı — liste Asterisk ACL'ine ve güvenlik duvarına aynen gider. Kapalıyken denetim
    yok."""
    if not _on(values, "TELEPHONY_ENABLED"):
        return []
    problems = []
    sources = values.get("TELEPHONY_ALLOW_IPS", "")
    if not sources:
        problems.append("TELEPHONY_ALLOW_IPS (softphone'un VPN / ofis çıkış adresleri; boşken telefon açılmaz)")
    for item in filter(None, sources.split(",")):
        try:
            net = ipaddress.IPv4Network(item, strict=False)
        except ValueError:
            net = None
        if net is None or not _IPV4_NET.fullmatch(item) or net.prefixlen == 0:
            problems.append(f"TELEPHONY_ALLOW_IPS geçersiz girdi: {item}")
    if not _IPV4.fullmatch(values.get("TELEPHONY_ADDRESS", "")):
        problems.append("TELEPHONY_ADDRESS (softphone'un ulaştığı sunucu IPv4 adresi)")
    return problems


def web_search_problems(values: dict[str, str]) -> list[str]:
    """Web araması (WA, ADR-107; her ortamda): açıkken platformun Brave anahtarı şart (`make bao-import` kasaya yalnızca
    agent-service ve runs-worker'a yazar; yoksa araç hiçbir koşuya verilmez). Çıkış vekili (`EGRESS_PROXY`,
    `search-egress` ağı) compose'da sabit (tests/test_compose_hardening.py). Kapalıyken denetim yok."""
    if not _on(values, "WEB_SEARCH_ENABLED"):
        return []
    key = values.get("BRAVE_API_KEY", "")
    if not key or PLACEHOLDER in key:
        return ["BRAVE_API_KEY (WEB_SEARCH_ENABLED=true; anahtarsız web araması açılmaz)"]
    return []


def guard_token_problems(values: dict[str, str]) -> list[str]:
    """Maske uçlarının belirteçleri (`GUARD_TOKEN_AGENT` / `_RUNS`; web araması ya da koşu ayrıntısı, KAY, açıkken):
    kasanın ürettiği uygulama sırlarıdır, `.env`'de olmaz; ilk geçişte `.env`'den alınırlarsa iki ayrı değer olmalı
    (guard-service aynı değerle açılmaz). Kasadaki değerleri `make guard-check` denetler. Değer basılmaz."""
    if not (_on(values, "WEB_SEARCH_ENABLED") or _on(values, "RUN_DETAIL_ENABLED")):
        return []
    agent = values.get("GUARD_TOKEN_AGENT")
    if agent and agent == values.get("GUARD_TOKEN_RUNS"):
        return ["GUARD_TOKEN_AGENT ile GUARD_TOKEN_RUNS ayrı değer olmalı"]
    return []


DOCGEN_TOKENS = ("DOCGEN_TOKEN_PORTAL", "DOCGEN_TOKEN_AGENT", "DOCGEN_TOKEN_RUNS")


def presentation_problems(values: dict[str, str]) -> list[str]:
    """Sunum motoru (SM, ADR-108; her ortamda, bayraktan bağımsız: docgen-service her kurulumda açılır). Çağıran başına
    belirteçler kasanın ürettiği uygulama sırlarıdır, `.env`'de olmaz; ilk geçişte `.env`'den alınırlarsa üçü ayrı
    değer olmalı (docgen-service aynı değerle açılmaz, security koşul 5). Değer basılmaz."""
    given = [values[k] for k in DOCGEN_TOKENS if values.get(k)]
    if len(set(given)) != len(given):
        return [f"{' / '.join(DOCGEN_TOKENS)} ayrı değer olmalı (ya da .env'den silinmeli: kasa üretir)"]
    return []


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
        end = "\n" if line.endswith("\n") else ""
        lines[i] = f"{key}={value.replace(PLACEHOLDER, values[source], 1)}{rest}{end}"
    return "".join(lines)


def missing_secrets(example: str, current: str) -> list[str]:
    """Örnekte yer tutucuyla (sır) tanımlı ama .env'de hiç olmayan anahtarlar."""
    have = {m.group(1) for line in current.splitlines() if (m := _LINE.match(line))}
    return [k for k in placeholders(example) if k not in have]


def compose_required(compose: str) -> set[str]:
    """compose.yml'de varsayılansız (`${KEY}` ya da `${KEY:?…}`) kullanılan değişkenler: .env'de olmazsa boş geçer."""
    return set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)(?:\}|:\?)", compose))


def missing_names(example: str, current: str, compose: str) -> list[str]:
    """`check`: eksik sırlar ve compose'un varsayılansız kullandığı, örnekte tanımlı ama .env'de olmayan ayarlar —
    ikisini de `sync` ekler (docs/18 › Bilinen eksikler 2)."""
    have = {m.group(1) for line in current.splitlines() if (m := _LINE.match(line))}
    defined = {m.group(1) for line in example.splitlines() if (m := _LINE.match(line))}
    return missing_secrets(example, current) + sorted((compose_required(compose) & defined) - have)


def sync(example: str, current: str, compose: str = "") -> tuple[str, list[str]]:
    """Eksik sırlar .env'in sonuna rastgele değerle (bağlantı dizesi değil — onların kaynağı zaten .env'de); compose'un
    varsayılansız kullandığı eksik ayarlar örnekteki değerle (DP: yeni kod eski .env ile yedek alırken düşmesin)."""
    keys = missing_secrets(example, current)
    have = {m.group(1) for line in current.splitlines() if (m := _LINE.match(line))}
    settings = sorted(k for k in compose_required(compose) - have - set(keys))
    lines = [line for line in example.splitlines() if (m := _LINE.match(line)) and m.group(1) in keys]
    if any("://" in line for line in lines):
        raise SystemExit("eksik bağlantı dizesi: elle ekle (parola kaynağı .env'de)")
    plain = [line for line in example.splitlines() if (m := _LINE.match(line)) and m.group(1) in settings]
    added = (fill("\n".join(lines) + "\n") if lines else "") + ("\n".join(plain) + "\n" if plain else "")
    found = keys + [m.group(1) for line in plain if (m := _LINE.match(line))]
    return (current.rstrip("\n") + "\n" + added if added else current), found


def _env() -> Path:          # HERE çağrı anında okunur (testler başka dizine çevirir)
    return HERE / ".env"


def _example() -> Path:
    return HERE / ".env.example"


def _compose() -> Path:
    return HERE / "compose.yml"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _init(_argv: list[str]) -> int:
    if _env().exists():
        print(">> .env zaten var; dokunulmadı")
        return 0
    old = os.umask(0o077)
    try:
        _env().write_text(fill(_example().read_text(encoding="utf-8")), encoding="utf-8")
    finally:
        os.umask(old)
    _env().chmod(0o600)
    print(">> .env oluşturuldu: sırlar rastgele (izin 600). Alan adı, SMTP ve GPU değerlerini gözden geçir.")
    return 0


def _sync(_argv: list[str]) -> int:
    if not _env().exists():
        print("HATA: .env yok (make init)", file=sys.stderr)
        return 1
    text, keys = sync(_example().read_text(encoding="utf-8"), _env().read_text(encoding="utf-8"), _read(_compose()))
    if keys:
        _env().write_text(text, encoding="utf-8")
        _env().chmod(0o600)
    print(f">> .env'e eklenenler: {', '.join(keys) if keys else 'yok'} (sırlar rastgele, değerler basılmadı)")
    return 0


def _value(argv: list[str]) -> int:
    """Betikler için tek bir GİZLİ OLMAYAN anahtarın değeri (DP); sır adı reddedilir, değer basılmaz."""
    key = next(iter(argv[2:]), "")
    if not key or _SECRET_NAME.search(key) or key in missing_secrets(_example().read_text(encoding="utf-8"), ""):
        print(f"HATA: {key or '?'} okunamaz (sır ya da ad yok)", file=sys.stderr)
        return 2
    raw = ""
    for line in _read(_env()).splitlines():
        if line.startswith(f"{key}="):
            raw = line.split("=", 1)[1]                      # son tanım geçerli (Compose gibi)
    if raw[:1] in ("'", '"') and raw[1:].find(raw[0]) >= 0:
        raw = raw[1:1 + raw[1:].find(raw[0])]                # tırnaklı: olduğu gibi
    else:
        raw = re.split(r"\s+#", raw, maxsplit=1)[0].strip()  # tırnaksız: satır içi yorum düşer
    print(raw)
    return 0


def _report(_argv: list[str]) -> int:
    """Ön kontrol (DP): yalnızca okur, değer basmaz — eksik sır, yer tutucu, üretim sorunu, eksik ayar anahtarı
    adları."""
    if not _env().exists():
        print("  .env yok")
        return 1
    text, ex = _env().read_text(encoding="utf-8"), _example().read_text(encoding="utf-8")
    values = {m.group(1): m.group(2) for line in text.splitlines() if (m := _LINE.match(line))}
    keys = [m.group(1) for line in ex.splitlines() if (m := _LINE.match(line))]
    print(f"  eksik sır (env-sync ekler): {', '.join(missing_secrets(ex, text)) or 'yok'}")
    print(f"  yer tutucu kalan: {', '.join(placeholders(text)) or 'yok'}")
    print(f"  örnekte olup .env'de olmayan ayar (compose varsayılanı geçer): "
          f"{', '.join(k for k in keys if k not in values) or 'yok'}")
    approles = missing_approles(_read(_compose())) if _compose().exists() else []
    print(f"  HISAR_ENV={values.get('HISAR_ENV', '?')}; üretim sorunları: "
          f"{', '.join(production_problems(values, approles)) or 'yok'}")
    return 0


def _verify(approles_missing: list[str]) -> int:
    """`check` ve `check-core`'un ortak denetimi; eksik kasa kimliği listesi çağırandan gelir."""
    if not _env().exists():
        print("HATA: .env yok (make init)", file=sys.stderr)
        return 1
    absent = missing_names(_example().read_text(encoding="utf-8"), _env().read_text(encoding="utf-8"),
                           _read(_compose()))
    if absent:
        print(f"HATA: .env'de yeni anahtar eksik: {', '.join(absent)} — 'make env-sync' ekler", file=sys.stderr)
        return 1
    left = placeholders(_env().read_text(encoding="utf-8"))
    if left:
        print(f"HATA: .env içinde '{PLACEHOLDER}' yer tutucusu kaldı: {', '.join(left)}", file=sys.stderr)
        print("  Yeni kurulumda: .env'i kaldırıp 'make init'. Var olan kurulumda: değerleri elle değiştir.",
              file=sys.stderr)
        return 1
    values = {m.group(1): m.group(2) for line in _env().read_text(encoding="utf-8").splitlines()
              if (m := _LINE.match(line))}
    insecure = (production_problems(values, approles_missing) + telephony_problems(values)
                + web_search_problems(values) + guard_token_problems(values) + presentation_problems(values))
    if insecure:
        print(f"HATA: HISAR_ENV={values.get('HISAR_ENV')} için ayarlanmalı: {', '.join(insecure)}", file=sys.stderr)
        return 1
    if _env().stat().st_mode & 0o077:
        _env().chmod(0o600)
        print(">> .env izni 600 yapıldı (yalnızca sahibi okur)")
    return 0


def _check(_argv: list[str]) -> int:
    """Tam denetim (uygulama hedefleri): kasa kimliği dosyaları dahil."""
    return _verify(missing_approles(_read(_compose()), HERE) if _compose().exists() else [])   # HERE çağrı anında


def _check_core(_argv: list[str]) -> int:
    """Çekirdek hedefleri (up, up-obs, up-mon): kimlik dosyası bağlamazlar; kimlik dışı her denetim."""
    return _verify([])


COMMANDS = {"init": _init, "sync": _sync, "value": _value, "report": _report, "check": _check,
            "check-core": _check_core}


def main(argv: list[str]) -> int:
    command = COMMANDS.get(argv[1] if len(argv) > 1 else "")
    if command is None:
        print(__doc__, file=sys.stderr)
        return 2
    return command(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))

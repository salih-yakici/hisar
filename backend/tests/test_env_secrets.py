"""`make init` sırları (infra/env_secrets.py, güvenlik incelemesi 2026-10): yer tutucu kalmaz, bağlantı dizesi
parolası aynı kullanıcının değişkeniyle tutar, biçim önekleri korunur; `make up` yer tutucuyu görürse durur."""
import importlib.util
import re
import secrets

import pytest
import yaml

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("env_secrets", INFRA_DIR / "env_secrets.py")
env_secrets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env_secrets)
_bao_spec = importlib.util.spec_from_file_location("bao_admin", INFRA_DIR / "openbao" / "bao_admin.py")
bao_admin = importlib.util.module_from_spec(_bao_spec)
_bao_spec.loader.exec_module(bao_admin)

EXAMPLE = (INFRA_DIR / ".env.example").read_text(encoding="utf-8")


def _env(text: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for line in text.splitlines() if (m := env_secrets._LINE.match(line))}


def test_example_has_placeholders_and_fill_removes_all():
    assert env_secrets.placeholders(EXAMPLE)
    filled = env_secrets.fill(EXAMPLE)
    assert env_secrets.placeholders(filled) == []
    assert filled.count("\n") == EXAMPLE.count("\n")                  # yorumlar ve satırlar yerinde


def test_dsn_passwords_match_their_user_variables():
    env = _env(env_secrets.fill(EXAMPLE))
    for key, value in env.items():
        m = re.match(r"^[a-z0-9+.\-]+://([^:/@]+):([^@]+)@", value)
        if m and m.group(1) in env_secrets.DSN_USERS:
            assert m.group(2) == env[env_secrets.DSN_USERS[m.group(1)]], key


def test_prefixes_and_formats_are_kept_and_values_differ():
    env = _env(env_secrets.fill(EXAMPLE))
    assert env["LITELLM_MASTER_KEY"].startswith("sk-")
    assert env["LANGFUSE_PUBLIC_KEY"].startswith("pk-lf-") and env["LANGFUSE_SECRET_KEY"].startswith("sk-lf-")
    assert re.fullmatch(r"[0-9a-f]{64}", env["LANGFUSE_ENCRYPTION_KEY"])
    assert env["POSTGRES_PASSWORD"] != env["HISAR_OWNER_PASSWORD"]
    assert _env(env_secrets.fill(EXAMPLE))["POSTGRES_PASSWORD"] != env["POSTGRES_PASSWORD"]


def test_inline_comment_survives():
    filled = env_secrets.fill("GRAFANA_ADMIN_PASSWORD=degistir         # yalnızca acil durum\n")
    assert filled.endswith("         # yalnızca acil durum\n") and "degistir" not in filled


def test_unknown_dsn_user_is_an_error_not_a_silent_mismatch():
    import pytest

    with pytest.raises(SystemExit):
        env_secrets.fill("X_URL=postgresql://bilinmeyen:degistir@postgres/x\n")


# Üretim ayarlarının tamamı (ADR-035): bunlarla sorun listesi boş olmalı
SECURE = {"SESSION_COOKIE_SECURE": "TRUE", "GRAFANA_COOKIE_SECURE": "true", "SMTP_STARTTLS": "true",
          "ALERT_SMTP_TLS": "true", "PORTAL_ORIGIN": "https://hisarportal.bulutpark.cloud",
          "API_ORIGIN": "https://hisarapi.bulutpark.cloud", "OPS_ORIGIN": "https://hisarops.bulutpark.cloud",
          "KC_HOSTNAME": "https://hisargiris.bulutpark.cloud", "TRAEFIK_STATIC": "traefik.prod.yml",
          "TRAEFIK_ENTRYPOINT": "websecure", "KC_COMMAND": "start", "ACME_EMAIL": "bt@bulutpark.com",
          "COMPOSE_PROFILES": "", "BACKUP_PASSPHRASE": "x" * 32, "SANDBOX_RUNTIME_CLASS": "gvisor"}


def test_production_requires_secure_cookies():
    assert env_secrets.production_problems({"HISAR_ENV": "local", "SESSION_COOKIE_SECURE": "false"}) == []
    assert env_secrets.production_problems({"HISAR_ENV": "test", "SESSION_COOKIE_SECURE": "false"}) == []
    problems = env_secrets.production_problems({"HISAR_ENV": "prod", **SECURE, "GRAFANA_COOKIE_SECURE": "false",
                                                "SMTP_STARTTLS": "false", "ALERT_SMTP_TLS": "false"})
    assert problems == ["GRAFANA_COOKIE_SECURE", "SMTP_STARTTLS ya da SMTP_SSL", "ALERT_SMTP_TLS"]
    assert env_secrets.production_problems({"HISAR_ENV": "staging", **SECURE}) == []
    assert env_secrets.production_problems({"HISAR_ENV": "prod", **SECURE, "SMTP_AUTH": "true"}) == [
        "SMTP_USER ve SMTP_PASSWORD (SMTP_AUTH=true)"]


def test_production_requires_tls_and_no_dev_escape_hatches():
    """ADR-035: dış adresler https, Traefik üretim ayarı, Keycloak start, geliştirme servisleri ve kaçışlar kapalı."""
    problems = env_secrets.production_problems({
        "HISAR_ENV": "prod", **SECURE, "PORTAL_ORIGIN": "http://hisarportal.bulutpark.cloud", "KC_COMMAND": "start-dev",
        "TRAEFIK_ENTRYPOINT": "web", "COMPOSE_PROFILES": "dev,monitoring", "SSO_DEV_DOMAINS": "x.test",
        "BACKUP_PASSPHRASE": "", "ACME_EMAIL": "", "SANDBOX_RUNTIME_CLASS": ""})
    assert "PORTAL_ORIGIN=https://…" in problems and "KC_COMMAND=start" in problems
    assert any(p.startswith("TRAEFIK_STATIC") for p in problems)
    assert {"COMPOSE_PROFILES içinde dev olmamalı", "SSO_DEV_DOMAINS boş olmalı", "BACKUP_PASSPHRASE",
            "ACME_EMAIL", "SANDBOX_RUNTIME_CLASS=gvisor"} <= set(problems)       # M1: sunucuda runc yok
    assert "SANDBOX_RUNTIME_CLASS" in _env(EXAMPLE)
    assert set(env_secrets.ORIGINS) <= set(_env(EXAMPLE)) | {"KC_HOSTNAME"}
    assert set(env_secrets.SECURE_IN_PRODUCTION) <= set(_env(EXAMPLE))      # örnekte tanımlı


def test_production_requires_vault_identities(tmp_path):
    """DZ3 A5 (ANAYASA §7.16): kasasız üretim yok. check-env compose'un kasa kimliği dosyalarına bakar; yerelde serbest."""
    compose = ("secrets:\n  approle-portal-api:\n    file: ./secrets/approle/portal-api.json\n"
               "  approle-ops-api:   # not\n    file: ./secrets/approle/ops-api.json   # yorum\n")
    (tmp_path / "secrets" / "approle").mkdir(parents=True)
    (tmp_path / "secrets" / "approle" / "ops-api.json").write_text("{}")
    missing = env_secrets.missing_approles(compose, tmp_path)
    assert missing == ["portal-api"]
    assert env_secrets.production_problems({"HISAR_ENV": "prod", **SECURE}, missing) == [
        "kasa kimliği yok: portal-api (make bao-bootstrap)"]
    assert env_secrets.production_problems({"HISAR_ENV": "local"}, missing) == []
    real = (env_secrets.HERE / "compose.yml").read_text(encoding="utf-8")
    assert "portal-api" in env_secrets._APPROLE.findall(real)          # örüntü gerçek compose'u okuyor


def test_gvisor_required_only_while_code_execution_is_on():
    """DP K1 b: sunucuda gVisor doğrulanana kadar kod çalıştırma kapalı yükseltme; açıkken gVisor şart kalır."""
    off = {"HISAR_ENV": "prod", **SECURE, "SANDBOX_RUNTIME_CLASS": "", "SANDBOX_ENABLED": "false"}
    assert env_secrets.production_problems(off) == []
    on = {**off, "SANDBOX_ENABLED": "true"}
    assert env_secrets.production_problems(on) == ["SANDBOX_RUNTIME_CLASS=gvisor"]
    assert "SANDBOX_ENABLED" in _env(EXAMPLE)


def test_server_models_require_reranker():
    """RR: GPU sunucusundaki modellerle arama yeniden sıralamasız çalışmaz; yerel (Ollama) none kalır."""
    base = {"HISAR_ENV": "prod", **SECURE}
    assert env_secrets.production_problems({**base, "MODEL_BACKEND": "vllm", "RERANKER": "none"}) == [
        "RERANKER=litellm"]
    assert env_secrets.production_problems({**base, "MODEL_BACKEND": "vllm", "RERANKER": "litellm"}) == []
    assert env_secrets.production_problems({**base, "MODEL_BACKEND": "ollama", "RERANKER": "none"}) == []
    assert "RERANKER" in _env(EXAMPLE)


def test_sync_appends_only_missing_secrets_and_keeps_existing_values():
    """M2 adım 6: yeni servis sırrı var olan .env'e eklenir; var olan değerler ve satırlar değişmez."""
    example = "A_SECRET=degistir   # a\nB_SECRET=degistir\nPLAIN=1\nC_URL=postgresql://hisar_app:degistir@pg/x\n"
    current = "A_SECRET=eski\nPLAIN=2\nC_URL=postgresql://hisar_app:p@pg/x\n"
    text, keys = env_secrets.sync(example, current)
    assert keys == ["B_SECRET"] and text.startswith(current)
    added = text[len(current):]
    assert added.startswith("B_SECRET=") and "degistir" not in added and len(added.split("=")[1].strip()) == 64
    assert env_secrets.sync(example, text) == (text, [])                           # ikinci kez: değişiklik yok
    assert env_secrets.missing_secrets(example, text) == []


def test_report_reads_only_and_never_prints_values(tmp_path, monkeypatch, capsys):
    """DP ön kontrolü: `report` yalnızca adları yazar; .env'e ve iznine dokunmaz."""
    secret = "cok-gizli-deger-123"
    env = tmp_path / ".env"
    env.write_text(f"HISAR_ENV=prod\nLITELLM_MASTER_KEY={secret}\nPOSTGRES_PASSWORD=degistir\n", encoding="utf-8")
    env.chmod(0o644)
    (tmp_path / ".env.example").write_text(EXAMPLE, encoding="utf-8")
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    before = (env.read_bytes(), env.stat().st_mode)
    assert env_secrets.main(["env_secrets.py", "report"]) == 0
    out = capsys.readouterr().out
    assert secret not in out and "POSTGRES_PASSWORD" in out and "üretim sorunları" in out
    assert (env.read_bytes(), env.stat().st_mode) == before                       # hiçbir şey yazılmadı


def test_value_reads_only_non_secret_keys(tmp_path, monkeypatch, capsys):
    """DP: betikler gizli olmayan tek anahtarı okur (SMTP_HOST gibi); sır adları ve yer tutuculu anahtarlar reddedilir."""
    env = tmp_path / ".env"
    env.write_text("SMTP_HOST=posta.ornek.com   # kurum\nSMTP_FROM='Hisar <noreply@ornek.com>'\n"
                   "LITELLM_MASTER_KEY=sk-gizli\nPOSTGRES_PASSWORD=gizli\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text(EXAMPLE, encoding="utf-8")
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    assert env_secrets.main(["env_secrets.py", "value", "SMTP_HOST"]) == 0
    assert capsys.readouterr().out.strip() == "posta.ornek.com"                   # yorum düşer
    assert env_secrets.main(["env_secrets.py", "value", "SMTP_FROM"]) == 0
    assert capsys.readouterr().out.strip() == "Hisar <noreply@ornek.com>"         # tırnaklı değer bütün
    for key in ("LITELLM_MASTER_KEY", "POSTGRES_PASSWORD", "SMTP_PASSWORD", "BACKUP_PASSPHRASE"):
        assert env_secrets.main(["env_secrets.py", "value", key]) == 2
        assert "gizli" not in capsys.readouterr().out


def test_sync_adds_settings_compose_needs_without_default():
    """DP: yeni kod eski .env ile çalışırken compose'un varsayılansız değişkeni boş geçmesin (yedek düştü, 2026-10-16).
    Sırlar rastgele, ayarlar örnekteki değerle; varsayılanı olan (`${K:-x}`) eklenmez."""
    example = "OBJECTSTORE_ROOT_USER=objectstore-admin\nOBJECTSTORE_ROOT_PASSWORD=degistir\nSANDBOX_ENABLED=true\n"
    compose = "a: ${OBJECTSTORE_ROOT_USER:?gerekli}\nb: ${OBJECTSTORE_ROOT_PASSWORD:?x}\nc: ${SANDBOX_ENABLED:-true}\n"
    text, added = env_secrets.sync(example, "HISAR_ENV=prod\n", compose)
    assert set(added) == {"OBJECTSTORE_ROOT_USER", "OBJECTSTORE_ROOT_PASSWORD"}
    assert "OBJECTSTORE_ROOT_USER=objectstore-admin" in text and "SANDBOX_ENABLED" not in text
    assert "OBJECTSTORE_ROOT_PASSWORD=degistir" not in text                      # sır rastgele
    assert env_secrets.sync(example, text, compose)[1] == []                       # yeniden çalıştırma: değişiklik yok


def test_check_names_what_sync_would_add():
    """docs/18 › Bilinen eksikler 2: check, eksik sırla birlikte compose'un varsayılansız ayarını da yakalar; örnekte
    tanımsız (sync'in ekleyemeyeceği) ad ve varsayılanlı ad sayılmaz."""
    example = "OBJECTSTORE_ROOT_USER=objectstore-admin\nOBJECTSTORE_ROOT_PASSWORD=degistir\nSANDBOX_ENABLED=true\n"
    compose = "a: ${OBJECTSTORE_ROOT_USER:?gerekli}\nb: ${SANDBOX_ENABLED:-true}\nc: ${HOSTNAME}\n"
    assert env_secrets.missing_names(example, "HISAR_ENV=prod\n", compose) == [
        "OBJECTSTORE_ROOT_PASSWORD", "OBJECTSTORE_ROOT_USER"]
    text, _ = env_secrets.sync(example, "HISAR_ENV=prod\n", compose)
    assert env_secrets.missing_names(example, text, compose) == []


def test_temporary_waf_http_passes_check_only_with_trusted_waf():
    """DP: WAF arka uç SSL'i kapalıyken TRAEFIK_ENTRYPOINT=wafhttp; WAF IP'si yoksa üretim denetimi geçmez."""
    base = {"HISAR_ENV": "prod", **SECURE, "TRAEFIK_ENTRYPOINT": "wafhttp", "WAF_BACKEND_TLS": "false"}
    assert any(p.startswith("TRAEFIK_STATIC") for p in env_secrets.production_problems(base))
    assert env_secrets.production_problems({**base, "TRUSTED_PROXY_IPS": "172.16.225.201"}) == []
    assert any(p.startswith("TRAEFIK_STATIC") for p in env_secrets.production_problems(
        {**base, "TRUSTED_PROXY_IPS": "172.16.225.201", "WAF_BACKEND_TLS": "true"}))


def test_core_check_skips_identities_full_check_requires_them(tmp_path, monkeypatch, capsys):
    """GH adım 2: çekirdek hedefleri (check-core) kimlik dosyasına bakmaz; uygulama hedefleri (check) bakar."""
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    (tmp_path / ".env.example").write_text("HISAR_ENV=local\n", encoding="utf-8")
    (tmp_path / "compose.yml").write_text(
        "secrets:\n  approle-portal-api:\n    file: ./secrets/approle/portal-api.json\n", encoding="utf-8")
    env = tmp_path / ".env"
    env.write_text("HISAR_ENV=prod\n" + "".join(f"{k}={v}\n" for k, v in SECURE.items()), encoding="utf-8")
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0
    capsys.readouterr()
    assert env_secrets.main(["env_secrets.py", "check"]) == 1
    assert "kasa kimliği yok: portal-api" in capsys.readouterr().err
    identity = tmp_path / "secrets" / "approle" / "portal-api.json"
    identity.parent.mkdir(parents=True)
    identity.write_text("{}")
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0
    assert env_secrets.main(["env_secrets.py", "check"]) == 0
    identity.unlink()
    env.write_text("HISAR_ENV=local\n", encoding="utf-8")
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0
    assert env_secrets.main(["env_secrets.py", "check"]) == 0


def _prerequisites(makefile: str, target: str) -> list[str]:
    return re.search(rf"^{re.escape(target)}:([^#\n]*)##", makefile, re.M).group(1).split()


def _identities_unknown_to_vault(compose: str, services: dict) -> list[str]:
    """check'in istediği kimlik dosyaları (`_APPROLE`: ./secrets/approle/<ad>.json) içinde bao-bootstrap'ın yazmadığı
    (services.toml'da servis olmayan)."""
    return sorted(set(env_secrets._APPROLE.findall(compose)) - set(services))


def test_core_targets_need_no_identity_app_targets_do():
    """GH adım 2: çekirdek hedefleri kimliksiz, uygulama hedefleri tam denetim. Gerekçeler testle bağlı: kimlik dosyası
    yalnızca app profilinde bağlanır; check'in istediği her kimliği (kök varken) vault_setup yazar (şart 3)."""
    makefile = (INFRA_DIR / "Makefile").read_text(encoding="utf-8")
    for target in ("up", "up-obs", "up-mon"):
        prereqs = _prerequisites(makefile, target)
        assert "check-env-core" in prereqs and "check-env" not in prereqs, target
    for target in ("up-app", "up-app-nobuild", "up-all"):
        assert "check-env" in _prerequisites(makefile, target), target
    text = (INFRA_DIR / "compose.yml").read_text(encoding="utf-8")
    compose = yaml.safe_load(text)
    for name, svc in compose["services"].items():
        sources = [s if isinstance(s, str) else s.get("source", "") for s in svc.get("secrets") or []]
        if any(s.startswith("approle-") for s in sources):
            # telephony yalnızca uygulama hedefleriyle açılır (Makefile APP_PROFILES; TEL)
            assert {"app", "telephony"} & set(svc.get("profiles") or []), name
    _, services = bao_admin.load_services()
    assert env_secrets._APPROLE.findall(text)
    assert _identities_unknown_to_vault(text, services) == []
    red = text + "  approle-yok:\n    file: ./secrets/approle/yok.json\n"     # kırmızı örnek: kasada servis yok
    assert _identities_unknown_to_vault(red, services) == ["yok"]



# ---------- TEL (ADR-106): telefon profili ----------

TELEPHONY_ON = {"TELEPHONY_ENABLED": "true", "TELEPHONY_ALLOW_IPS": "192.0.2.10,198.51.100.0/24",
                "TELEPHONY_ADDRESS": "10.0.0.5"}


def test_telephony_check_only_when_enabled():
    assert env_secrets.telephony_problems({}) == []
    assert env_secrets.telephony_problems({"TELEPHONY_ENABLED": "false", "TELEPHONY_ALLOW_IPS": "x"}) == []
    assert env_secrets.telephony_problems(TELEPHONY_ON) == []


@pytest.mark.parametrize(("key", "value", "problem"), [
    ("TELEPHONY_ALLOW_IPS", "", "TELEPHONY_ALLOW_IPS (softphone"),
    ("TELEPHONY_ALLOW_IPS", "0.0.0.0/0", "geçersiz girdi: 0.0.0.0/0"),
    ("TELEPHONY_ALLOW_IPS", "192.0.2.10,10.0.0.1;x", "geçersiz girdi: 10.0.0.1;x"),
    ("TELEPHONY_ALLOW_IPS", "fe80::1", "geçersiz girdi: fe80::1"),
    ("TELEPHONY_ALLOW_IPS", "10.0.0.256", "geçersiz girdi: 10.0.0.256"),
    ("TELEPHONY_ADDRESS", "", "TELEPHONY_ADDRESS"),
    ("TELEPHONY_ADDRESS", "sip.example", "TELEPHONY_ADDRESS"),
])
def test_telephony_on_requires_allow_list_and_address(key, value, problem):
    """T2: telefon açıkken izin listesi boşsa profil açılmaz (check-env up-app'ten önce durur); liste Asterisk ACL'ine
    ve güvenlik duvarına aynen gittiği için her girdi IPv4 adres / ağ, herkesi kapsayan /0 yok."""
    problems = env_secrets.telephony_problems({**TELEPHONY_ON, key: value})
    assert any(problem in p for p in problems), problems


def test_check_stops_when_telephony_is_on_without_allow_list(tmp_path, monkeypatch, capsys):
    """Yerelde de (HISAR_ENV=local): telefon güvenlik ayarı ortama bağlı değil."""
    example = (INFRA_DIR / ".env.example").read_text(encoding="utf-8")
    env = env_secrets.fill(example).replace("TELEPHONY_ENABLED=false", "TELEPHONY_ENABLED=true")
    (tmp_path / ".env.example").write_text(example)
    (tmp_path / ".env").write_text(env)
    (tmp_path / "compose.yml").write_text("services: {}\n")
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 1
    assert "TELEPHONY_ALLOW_IPS" in capsys.readouterr().err
    (tmp_path / ".env").write_text(env.replace("TELEPHONY_ALLOW_IPS=", "TELEPHONY_ALLOW_IPS=192.0.2.10"))
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0, capsys.readouterr().err


# ---------- WA (ADR-107): web araması ----------

def test_web_search_check_only_when_enabled():
    assert env_secrets.web_search_problems({}) == []
    assert env_secrets.web_search_problems({"WEB_SEARCH_ENABLED": "false"}) == []
    assert env_secrets.web_search_problems({"WEB_SEARCH_ENABLED": "true", "BRAVE_API_KEY": "anahtar"}) == []


@pytest.mark.parametrize(("extra", "problem"), [
    ({}, "BRAVE_API_KEY"),
    ({"BRAVE_API_KEY": ""}, "BRAVE_API_KEY"),
    ({"BRAVE_API_KEY": "degistir"}, "BRAVE_API_KEY"),
])
def test_web_search_on_requires_key(extra, problem):
    """Açıkken anahtarsız kurulum durur."""
    problems = env_secrets.web_search_problems({"WEB_SEARCH_ENABLED": "true", **extra})
    assert any(problem in p for p in problems), problems


@pytest.mark.parametrize(("flags", "stops"), [
    ({}, False), ({"WEB_SEARCH_ENABLED": "true"}, True), ({"RUN_DETAIL_ENABLED": "true"}, True),
    ({"WEB_SEARCH_ENABLED": "true", "RUN_DETAIL_ENABLED": "true"}, True)])
def test_guard_mask_tokens_from_env_must_differ(flags, stops):
    """Web araması (WA) ya da koşu ayrıntısı (KAY) açıkken guard belirteçleri `.env`'den kasaya ilk geçişte alınırsa
    ayrı olmalı (çift başına, security teslim notu); tek ileti, değersiz. `.env`'de olmamaları sorun değil: kasa
    üretir."""
    problems = env_secrets.guard_token_problems({**flags, "GUARD_TOKEN_AGENT": "ayni", "GUARD_TOKEN_RUNS": "ayni"})
    assert (["ayrı değer" in p for p in problems] == [True]) is stops and not any("ayni" in p for p in problems)
    assert env_secrets.guard_token_problems({**flags, "GUARD_TOKEN_AGENT": "a", "GUARD_TOKEN_RUNS": "b"}) == []
    assert env_secrets.guard_token_problems(flags) == []


def test_check_stops_when_run_detail_is_on_with_shared_guard_token(tmp_path, monkeypatch, capsys):
    """KAY: web araması kapalıyken de; Brave anahtarı istenmez."""
    example = (INFRA_DIR / ".env.example").read_text(encoding="utf-8")
    env = env_secrets.fill(example).replace("RUN_DETAIL_ENABLED=false", "RUN_DETAIL_ENABLED=true")
    (tmp_path / ".env.example").write_text(example)
    (tmp_path / ".env").write_text(env)
    (tmp_path / "compose.yml").write_text("services: {}\n")
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0, capsys.readouterr().err
    (tmp_path / ".env").write_text(env + "GUARD_TOKEN_AGENT=ayni-deger\nGUARD_TOKEN_RUNS=ayni-deger\n")
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 1
    err = capsys.readouterr().err
    assert "GUARD_TOKEN_AGENT ile GUARD_TOKEN_RUNS" in err and "ayni-deger" not in err


# ---------- SM (ADR-108): sunum motoru belirteçleri ----------

@pytest.mark.parametrize(("values", "ok"), [
    ({}, True),
    ({"DOCGEN_TOKEN_PORTAL": "a", "DOCGEN_TOKEN_AGENT": "b", "DOCGEN_TOKEN_RUNS": "c"}, True),
    ({"DOCGEN_TOKEN_PORTAL": "a"}, True),
    ({"DOCGEN_TOKEN_PORTAL": "ayni", "DOCGEN_TOKEN_RUNS": "ayni"}, False),
    ({"DOCGEN_TOKEN_AGENT": "ayni", "DOCGEN_TOKEN_RUNS": "ayni", "PRESENTATIONS_ENABLED": "false"}, False),
])
def test_docgen_tokens_from_env_must_differ(values, ok):
    """Belirteçler kasada üretilir (.env'de yok); ilk geçişte .env'den alınırsa çağıran başına ayrı olmalı (security
    koşul 5), bayrak kapalıyken de: docgen-service her kurulumda açılır. İleti değer taşımaz."""
    problems = env_secrets.presentation_problems(values)
    assert (problems == []) is ok, problems
    assert not any("ayni" in p for p in problems)


def test_check_stops_when_web_search_is_on_without_key(tmp_path, monkeypatch, capsys):
    """Yerelde de (HISAR_ENV=local); hata yalnızca anahtar adını yazar, değeri değil."""
    example = (INFRA_DIR / ".env.example").read_text(encoding="utf-8")
    env = env_secrets.fill(example).replace("WEB_SEARCH_ENABLED=false", "WEB_SEARCH_ENABLED=true")
    (tmp_path / ".env.example").write_text(example)
    (tmp_path / ".env").write_text(env)
    (tmp_path / "compose.yml").write_text("services: {}\n")
    monkeypatch.setattr(env_secrets, "HERE", tmp_path)
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 1
    assert "BRAVE_API_KEY" in capsys.readouterr().err
    key = secrets.token_urlsafe(24)
    (tmp_path / ".env").write_text(env.replace("BRAVE_API_KEY=", f"BRAVE_API_KEY={key}"))
    assert env_secrets.main(["env_secrets.py", "check-core"]) == 0
    out = capsys.readouterr()
    assert key not in out.out + out.err

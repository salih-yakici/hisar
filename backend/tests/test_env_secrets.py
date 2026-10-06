"""`make init` sırları (infra/env_secrets.py, güvenlik incelemesi 2026-10): yer tutucu kalmaz, bağlantı dizesi
parolası aynı kullanıcının değişkeniyle tutar, biçim önekleri korunur; `make up` yer tutucuyu görürse durur."""
import importlib.util
import re

from hisar_core.config import INFRA_DIR

spec = importlib.util.spec_from_file_location("env_secrets", INFRA_DIR / "env_secrets.py")
env_secrets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env_secrets)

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
    assert env["POSTGRES_PASSWORD"] != env["HISAR_APP_PASSWORD"]
    assert _env(env_secrets.fill(EXAMPLE))["POSTGRES_PASSWORD"] != env["POSTGRES_PASSWORD"]


def test_inline_comment_survives():
    filled = env_secrets.fill("GRAFANA_ADMIN_PASSWORD=degistir         # yalnızca acil durum\n")
    assert filled.endswith("         # yalnızca acil durum\n") and "degistir" not in filled


def test_unknown_dsn_user_is_an_error_not_a_silent_mismatch():
    import pytest

    with pytest.raises(SystemExit):
        env_secrets.fill("X_URL=postgresql://bilinmeyen:degistir@postgres/x\n")


def test_production_requires_secure_cookies():
    assert env_secrets.production_problems({"HISAR_ENV": "local", "SESSION_COOKIE_SECURE": "false"}) == []
    secure = {"SESSION_COOKIE_SECURE": "TRUE", "GRAFANA_COOKIE_SECURE": "true", "SMTP_STARTTLS": "true",
              "ALERT_SMTP_TLS": "true"}
    assert env_secrets.production_problems({"HISAR_ENV": "prod", "SESSION_COOKIE_SECURE": "true"}) == [
        "GRAFANA_COOKIE_SECURE", "SMTP_STARTTLS ya da SMTP_SSL", "ALERT_SMTP_TLS"]
    assert env_secrets.production_problems({"HISAR_ENV": "staging", **secure}) == []
    assert env_secrets.production_problems({"HISAR_ENV": "prod", **secure, "SMTP_AUTH": "true"}) == [
        "SMTP_USER ve SMTP_PASSWORD (SMTP_AUTH=true)"]
    assert set(env_secrets.SECURE_IN_PRODUCTION) <= set(_env(EXAMPLE))      # örnekte tanımlı

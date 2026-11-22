"""Alloy log maskelemesi (ADR-016 md. 4): config.alloy'daki stage.replace kuralları gerçek log biçimlerine
uygulanır. Alloy anlamı: eşleşmedeki her yakalama grubu `replace` ile değişir. Güvenlik incelemesi 2026-10:
gömme belirteci (?t=hes_…) Traefik erişim logundan Loki'ye açık gidiyordu."""
import json
import re

import pytest

from hisar_core.config import INFRA_DIR

STAGE = re.compile(r'stage\.replace\s*\{(?:\s*//[^\n]*)*\s*expression\s*=\s*"((?:[^"\\]|\\.)*)"\s*replace\s*=\s*"((?:[^"\\]|\\.)*)"')


def _rules() -> list[tuple[re.Pattern[str], str]]:
    text = (INFRA_DIR / "observability/alloy/config.alloy").read_text(encoding="utf-8")
    return [(re.compile(json.loads(f'"{e}"')), json.loads(f'"{r}"')) for e, r in STAGE.findall(text)]


def mask(line: str) -> str:
    for pattern, replace in _rules():
        def sub(m: re.Match[str], replace: str = replace) -> str:
            if not m.re.groups:
                return replace
            out, last = [], m.start()
            for g in range(1, m.re.groups + 1):
                if m.start(g) < 0:
                    continue
                out += [m.string[last:m.start(g)], replace]
                last = m.end(g)
            return "".join(out) + m.string[last:m.end()]
        line = pattern.sub(sub, line)
    return line


def test_rules_are_found():
    assert len(_rules()) >= 8


@pytest.mark.parametrize(("line", "secret"), [
    ('{"RequestPath":"/embed/v1/frame?t=hes_AbCdEf123456_-xyz","RequestPort":"8088"}', "AbCdEf123456_-xyz"),
    ('{"RequestPath":"/auth/callback?state=s7T4t3xyz\\u0026code=c0de1234.abcd","RequestPort":"8088"}', "c0de1234.abcd"),
    ('{"RequestPath":"/auth/callback?state=s7T4t3xyz\\u0026code=c0de1234.abcd"}', "s7T4t3xyz"),
    ("embed oturumu hes_ZZZZyyyy9999 açıldı", "ZZZZyyyy9999"),
    ("Authorization: Bearer abcdef.ghijkl", "abcdef.ghijkl"),
    ("postgresql://hisar_app:Parola123@postgres:5432/hisar", "Parola123"),
    ('{"client_secret":"s3cr3tdeger"}', "s3cr3tdeger"),
    ("anahtar sk-1234567890abcdef", "1234567890abcdef"),
    # Keycloak JSON log satırı (message içinde kaçışlı tırnak) ve düz biçim (3. tur Ö6)
    ('{"loggerName":"org.keycloak.events","message":"type=\\"LOGIN_ERROR\\", userId=\\"null\\", '
     'error=\\"user_not_found\\", username=\\"Gizli.Parola123\\", auth_method=\\"openid-connect\\""}',
     "Gizli.Parola123"),
    ('type="LOGIN_ERROR", error="user_not_found", username="ali@firma.com"', "ali@firma.com"),
    # RustFS IAM uyarısı (DZ3 A5): gizli anahtarın baş / son harfi ve uzunluğu da gitmesin
    ('{"level":"WARN","error":"Credentials { access_key: \\"portal-docs\\", secret_key: A***H|32, '
     'session_token: , status: \\"on\\" }"}', "A***H|32"),
    ("secret_key: m***W|64, session_token: ,", "W|64"),
])
def test_secrets_are_masked(line, secret):
    masked = mask(line)
    assert secret not in masked, masked


@pytest.mark.parametrize("line", [
    '{"RequestPath":"/collections?limit=20\\u0026sort=name","status":200}',
    '{"error_code":"archive_too_large","max_tokens":8000}',
    "GET /assistants?tab=ayarlar 200",           # t ile başlayan başka parametre maskelenmez
    'type="LOGIN_ERROR", userId="3f1c", error="invalid_user_credentials"',   # olay türü ve userId kalır
    'Credentials { access_key: \\"portal-docs\\", status: \\"on\\" }',    # erişim anahtarı (kullanıcı adı) kalır
])
def test_operational_fields_survive(line):
    assert mask(line) == line


def test_postgres_logs_no_values_or_failing_statements():
    """DZ3 A5 (ANAYASA §7.7): Postgres hata satırı kısıt ihlalindeki değeri (DETAIL) ve hatalı ifadeyi (STATEMENT)
    yazmaz — `terse` DETAIL / HINT / QUERY / CONTEXT'i, `panic` STATEMENT'ı kaldırır (PostgreSQL 16 belgesi)."""
    import yaml
    command = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))["services"]["postgres"]["command"]
    flags = {command[i + 1] for i, part in enumerate(command[:-1]) if part == "-c"}
    assert {"log_error_verbosity=terse", "log_min_error_statement=panic"} <= flags


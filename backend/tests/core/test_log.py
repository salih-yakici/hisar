"""ADR-016: log satırı biçimi ve maskeleme (ikinci savunma hattı)."""
import json
import logging

import pytest

from hisar_core.log import (
    JsonFormatter,
    is_secret_name,
    job_id_var,
    redact,
    request_id_var,
    secret_spans,
    tenant_id_var,
)


@pytest.mark.parametrize(
    ("raw", "leak"),
    [
        ("anahtar sk-AbCdEf123456789 reddedildi", "sk-AbCdEf123456789"),
        ("Authorization: Bearer abc.def-ghi", "abc.def-ghi"),
        ("token eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiIxMjMifQ.c2lnbmF0dXJl", "eyJzdWIiOiIxMjMifQ"),
        ('{"password": "Gizli-123"}', "Gizli-123"),
        ("/auth/callback?code=abc123&state=xyz", "abc123"),
        ("client_secret=s3cr3t-deger", "s3cr3t-deger"),
        ("cookie: hisar_session=oturum-degeri", "oturum-degeri"),
        ("cookie: __Host-hisar_session=oturum-degeri", "oturum-degeri"),
    ],
)
def test_redact_hides_secret_values(raw, leak):
    assert leak not in redact(raw)


def test_redact_keeps_ordinary_text():
    text = "kiracı acme için anahtar listesi alındı (12 kayıt)"
    assert redact(text) == text


def _format(msg: str, **extra) -> dict:
    record = logging.LogRecord("hisar.test", logging.INFO, __file__, 1, msg, None, None)
    for k, v in extra.items():
        setattr(record, k, v)
    return json.loads(JsonFormatter("portal-api").format(record))


def test_line_carries_context_and_structured_fields():
    r_tok, t_tok, j_tok = request_id_var.set("rid-1"), tenant_id_var.set("tid-1"), job_id_var.set("job-1")
    try:
        line = _format("http.request", status=200, path="/tenants/me")
    finally:
        request_id_var.reset(r_tok)
        tenant_id_var.reset(t_tok)
        job_id_var.reset(j_tok)
    assert line["service"] == "portal-api" and line["level"] == "info" and line["event"] == "http.request"
    assert line["request_id"] == "rid-1" and line["tenant_id"] == "tid-1" and line["job_id"] == "job-1"
    assert line["status"] == 200 and line["path"] == "/tenants/me"


def test_structured_fields_are_redacted_too():
    line = _format("litellm.error", detail="Bearer sk-AbCdEf123456789 geçersiz")
    assert "sk-AbCdEf123456789" not in json.dumps(line)


# --- 3. tur Z2: istisna mesajındaki veri loga düşmez ---

def _format_exc(exc: BaseException) -> dict:
    try:
        raise exc
    except type(exc):
        import sys

        record = logging.LogRecord("hisar.http", logging.ERROR, __file__, 1, "http.unhandled_error", None, sys.exc_info())
    return json.loads(JsonFormatter("portal-api").format(record))


SECRET = "GIZLI MUSTERI BELGE ICERIGI musteri@ornek.com"


def test_sqlalchemy_statement_error_parameters_are_hidden():
    from sqlalchemy.exc import IntegrityError

    exc = IntegrityError("INSERT INTO chunks (content) VALUES ($1)", (SECRET,), Exception(f"DETAIL: Key (email)=({SECRET})"))
    line = _format_exc(exc)
    assert SECRET not in json.dumps(line, ensure_ascii=False)
    assert line["exc_type"] == "IntegrityError" and "[mesaj gizlendi" in line["traceback"]


def test_chained_cause_message_is_hidden_too():
    from sqlalchemy.exc import DataError

    try:
        try:
            raise DataError("UPDATE users SET email=$1", (SECRET,), ValueError(SECRET))
        except DataError as inner:
            raise RuntimeError("kayıt başarısız") from inner
    except RuntimeError as outer:
        line = _format_exc(outer)
    dump = json.dumps(line, ensure_ascii=False)
    assert SECRET not in dump and "kayıt başarısız" in dump and "DataError" in dump


def test_pydantic_input_value_is_hidden():
    from pydantic import BaseModel, ValidationError

    class M(BaseModel):
        n: int

    try:
        M(n=SECRET)
    except ValidationError as exc:
        line = _format_exc(exc)
    assert SECRET not in json.dumps(line, ensure_ascii=False)


def test_ordinary_error_keeps_message_and_frames():
    line = _format_exc(ConnectionError("bağlantı reddedildi: litellm:4000"))
    assert "bağlantı reddedildi" in line["traceback"] and "test_log.py" in line["traceback"]


def test_engine_hides_sql_parameters():
    from hisar_core.db import make_engine

    engine = make_engine("postgresql+psycopg://u:p@localhost:1/db")
    assert engine.sync_engine.hide_parameters is True


# --- 3. tur Y6: maskeleme açıkları ---

@pytest.mark.parametrize(
    ("raw", "leak"),
    [
        ("Authorization: Basic dXNlcjpwYXNzd29yZA==", "dXNlcjpwYXNzd29yZA=="),
        ("refresh_token=opaque-refresh-123", "opaque-refresh-123"),
        ('{"access_token": "opaque-access-456"}', "opaque-access-456"),
        ("api_key=ak-777-gizli", "ak-777-gizli"),
        ("x-api-key: xk-888-gizli", "xk-888-gizli"),
        ("code_verifier=pkce-verifier-999", "pkce-verifier-999"),
        ("pwd=kisa-parola", "kisa-parola"),
        ("postgresql+psycopg://hisar_app:Dsn-Parola-1@postgres:5432/hisar", "Dsn-Parola-1"),
        ("redis://portal:Redis-Parola-2@redis:6379/0", "Redis-Parola-2"),
        ('password="iki kelimeli parola"', "kelimeli parola"),
        ('{\\"client_secret\\":\\"kacisli-sir\\"}', "kacisli-sir"),
    ],
)
def test_redact_y6_gaps(raw, leak):
    assert leak not in redact(raw)


@pytest.mark.parametrize(
    "text",
    [
        '{"error_code": "invalid_login_state", "status": 400}',
        '{"max_tokens": 8000, "request_output_tokens": 8000}',
        "keys_per_tenant=50 api_key_id=abc",
    ],
)
def test_redact_keeps_operational_fields(text):
    """Alarmlar error_code'a göre süzer; kısıt adları ve kimlikler maskelenmez."""
    assert redact(text) == text


# --- KAY Ş3: birleşik ve Türkçe adlar, tek tırnak; saklanan metin için aralıklar ---

@pytest.mark.parametrize(
    ("raw", "leak"),
    [
        ("accessToken=opaque-123", "opaque-123"),
        ('{"clientSecret": "gizli-456"}', "gizli-456"),
        ("dbPassword: gizli-789", "gizli-789"),
        ("parola: Kale-1", "Kale-1"),
        ("Şifreniz = Kale-2", "Kale-2"),
        ("password='abc def'", "def"),
        ("{'token': 'abc def'}", "def"),
        ('password="kaçışlı \\" devam"', "devam"),
    ],
)
def test_redact_joined_turkish_and_single_quoted_names(raw, leak):
    assert leak not in redact(raw)
    assert any(raw.find(leak) >= start and raw.find(leak) + len(leak) <= end for start, end in secret_spans(raw))


@pytest.mark.parametrize("msg", ["token='yarım kalan", "şifre: Kale-1", "accessToken=abc", "parola: [", "it's token=x"])
def test_new_names_keep_the_alarm_fields(msg):
    """Alarmlar JSON satırındaki `error_code` ve `status`'u okur: yeni adlar ve kapanmamış tek tırnak onları yutmaz."""
    line = _format(msg, error_code="invalid_login_state", status=400, max_tokens=8000)
    assert (line["error_code"], line["status"], line["max_tokens"]) == ("invalid_login_state", 400, 8000)


def test_secret_spans_run_to_the_end_when_the_quote_is_open():
    for text in ('password = "iki kelime, devamı', "token: 'iki kelime; devamı", '{\\"secret\\":\\"iki kelime'):
        assert secret_spans(text)[-1][1] == len(text)
    assert secret_spans("error_code=ab max_tokens: 5 api_key_id=7 keys_per_tenant=3") == ()


def test_secret_names():
    for name in ("password", "dbPassword", "accessToken", "x-api-key", "API Key", "Şifre", "ŞİFRE", "Kullanıcı parolası"):
        assert is_secret_name(name), name
    for name in ("error_code", "max_tokens", "request_output_tokens", "api_key_id", "keys_per_tenant", "query", "code"):
        assert not is_secret_name(name), name

"""ADR-016: log satırı biçimi ve maskeleme (ikinci savunma hattı)."""
import json
import logging

import pytest

from hisar_core.log import JsonFormatter, redact, request_id_var, tenant_id_var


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
    r_tok, t_tok = request_id_var.set("rid-1"), tenant_id_var.set("tid-1")
    try:
        line = _format("http.request", status=200, path="/tenants/me")
    finally:
        request_id_var.reset(r_tok)
        tenant_id_var.reset(t_tok)
    assert line["service"] == "portal-api" and line["level"] == "info" and line["event"] == "http.request"
    assert line["request_id"] == "rid-1" and line["tenant_id"] == "tid-1"
    assert line["status"] == 200 and line["path"] == "/tenants/me"


def test_structured_fields_are_redacted_too():
    line = _format("litellm.error", detail="Bearer sk-AbCdEf123456789 geçersiz")
    assert "sk-AbCdEf123456789" not in json.dumps(line)

"""ADR-016: log satırı biçimi ve maskeleme (ikinci savunma hattı)."""
import json
import logging
import time

import pytest

from hisar_core.log import (
    TOO_DEEP,
    JsonFormatter,
    is_secret_name,
    job_id_var,
    redact,
    request_id_var,
    secret_spans,
    tenant_id_var,
)
from tests.core.pair_samples import NOT_PAIRS, OPEN, SAMPLES, WORST
from tests.core.quiet_heap import quiet_heap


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


NESTED = '{"password": {"a": {"b": "x}"}, "c": "gizli-c"}, "sonra": "açık"}'


@pytest.mark.parametrize(
    ("raw", "leak"),
    [
        ("AWS_SECRET_ACCESS_KEY=wJalr/gizli", "wJalr/gizli"),
        ('"access_key": "gizli-1"', "gizli-1"),
        ("private_key: gizli-2", "gizli-2"),
        ("passphrase = 'iki kelime'", "kelime"),
        ("password2=gizli-3", "gizli-3"),
        ("https://b.example/x?se=1&sig=gizli%2B4&sp=r", "gizli%2B4"),
        ("https://s3.example/x?X-Amz-Signature=abc123def", "abc123def"),
        ("os.environ['PASSWORD'] = 'gizli-5'", "gizli-5"),
        ("mysql --password gizli-6 -h db", "gizli-6"),
        ("mysql --password 'iki kelime' -h db", "kelime"),
        ("<password>iki kelime</password>", "iki kelime"),
        ('<ns:clientSecret type="x">gizli-7', "gizli-7"),
        ("<token><![CDATA[a<b gizli]]></token>", "a<b gizli"),
        ("Authorization: Token gizli-8", "gizli-8"),
        ("postgres://u:p@rola@db:5432/x", "rola"),
        ("redis://:gizli-10@redis:6379", "gizli-10"),
        (NESTED, "gizli-c"),
        (NESTED.replace('"', '\\"'), "gizli-c"),
        ('{"token": ["a]", "gizli-9"]}', "gizli-9"),
        ('{"secret": {"a": "açık kalan, uzun', "açık kalan, uzun"),
    ],
)
def test_other_secret_formats(raw, leak):
    assert leak not in redact(raw)
    assert any(raw.find(leak) >= start and raw.find(leak) + len(leak) <= end for start, end in secret_spans(raw))


def test_masking_stops_where_the_value_ends():
    assert redact(NESTED) == '{"password": ***, "sonra": "açık"}'
    assert redact("postgres://u:p@rola@db:5432/x?mail=a@b.com") == "postgres://u:***@db:5432/x?mail=a@b.com"
    assert redact("mysql --password gizli -h db") == "mysql --password *** -h db"
    assert redact("https://b.example/x?sig=ab&sp=r") == "https://b.example/x?sig=***&sp=r"


@pytest.mark.parametrize("text", [
    "gh pr list --state open --code x", "komut <password> değerini ister", "key=5 monkey: 3 public_key=abc signature=f(x)",
    "access_key_id=AKIA1 max_tokens=5 api_key_id=7 token_count: 3", "--password -h db", "design=2&sigma=3",
])
def test_harmless_fields_stay(text):
    assert redact(text) == text


HEADERS = {"pkcs8": "PRIVATE KEY", "rsa": "RSA PRIVATE KEY", "openssh": "OPENSSH PRIVATE KEY",
           "encrypted": "ENCRYPTED PRIVATE KEY", "pgp": "PGP PRIVATE KEY BLOCK"}


def _pem(kind: str, lines: int = 3) -> str:
    return "\n".join((f"-----BEGIN {kind}-----", *["MIIEvQIBADANBgkq+/hkiG9w0"] * lines, f"-----END {kind}-----"))


@pytest.mark.parametrize("kind", HEADERS.values(), ids=HEADERS)
def test_private_key_block_is_one_span(kind):
    block = _pem(kind)
    for text in (block, block.replace("\n", "\\n"), block.replace("\n", "\r\n")):         # logda kaçışlı satır sonu
        raw = f"önce {text} sonra"
        assert secret_spans(raw) == ((5, 5 + len(text)),)
        assert redact(raw) == "önce *** sonra"
        still_open = raw[:raw.index("-----END")]
        assert secret_spans(still_open) == ((5, len(still_open)),)


@pytest.mark.parametrize("seed", ["a.", "sk-", "a://b:", "eyJaaaaa.", '{"password":', "token:[", "<token>", "-----BEGIN ", *WORST])
def test_masking_time_is_linear(seed):
    """20.000 karakterlik en kötü metin: olay döngüsünde koşar (eskiden "a." 800 ms sürüyordu)."""
    text = ('{"value":1,' + seed * 20_000)[:20_000] + "\n"                # sonda kapanmamış tırnak
    with quiet_heap():
        started = time.process_time()                                    # iş saf CPU: makinenin yükü sayılmaz
        secret_spans(text)
        assert time.process_time() - started < 0.2


@pytest.mark.parametrize("kind", ["PUBLIC KEY", "CERTIFICATE", "PGP PUBLIC KEY BLOCK"])
def test_public_blocks_stay(kind):
    assert redact(_pem(kind)) == _pem(kind)


@pytest.mark.parametrize("msg", [
    "token='yarım kalan", "şifre: Kale-1", "accessToken=abc", "parola: [", "it's token=x", 'yanıt {"password": "a',
    _pem("RSA PRIVATE KEY"), _pem("RSA PRIVATE KEY")[:60], '{"private_key": "' + _pem("PRIVATE KEY")[:50],
    '{\\"parola\\": \\"\\", \\"x\\": 1}', '{"password": ""}', "password=abc\\", 'password=a"b\\"c', "<password>x"])
def test_line_stays_valid_json_and_keeps_the_alarm_fields(msg):
    """Alarmlar `error_code` ve `status`'u okur: gizleme kendi alanında biter, tırnak ve kaçış bozulmaz."""
    line = _format(msg, error_code="invalid_login_state", status=400, max_tokens=8000, detail=msg, parts=[msg])
    assert (line["error_code"], line["status"], line["max_tokens"]) == ("invalid_login_state", 400, 8000)
    assert line["event"] == line["detail"] == line["parts"][0] == redact(msg)
    assert "MIIE" not in json.dumps(line)


def test_secret_named_fields_are_hidden_whatever_their_type():
    line = _format("olay", password="", dbPassword=None, api_key={"a": ["gizli"]}, nested={"token": 5, "açık": (1, "b")})
    assert (line["password"], line["dbPassword"], line["api_key"]) == ("***", "***", "***")
    assert line["nested"] == {"token": "***", "açık": [1, "b"]}


@pytest.mark.parametrize("name", ["db.password", "http.cookie", "user password", "/x/token", "x:secret", "token ",
                                  "Kullanıcı parolası",
                                  "http.code", "x.state"])
def test_field_is_hidden_when_its_name_ends_with_a_secret_name(name):
    line = _format("olay", detail={name: "gizli-1", "liste": [{name: ["gizli-2"]}]})
    assert line["detail"] == {name: "***", "liste": [{name: "***"}]}


@pytest.mark.parametrize(("name", "leak"), [
    ("sk-AbCdEf123456789", "AbCdEf"), ("password=gizli-3", "gizli-3"), ("redis://u:gizli-4@h", "gizli-4"),
    ("redis://:gizli-5@h", "gizli-5"), (_pem("PRIVATE KEY"), "MIIE")])
def test_secret_inside_a_field_name_is_hidden(name, leak):
    line = _format("olay", detail={name: 1, "x": {name: 2}})
    assert leak not in json.dumps(line) and list(line["detail"].values()) == [1, {redact(name): 2}]


@pytest.mark.parametrize("text", SAMPLES.values(), ids=SAMPLES)
def test_value_of_a_named_pair_is_hidden(text):
    assert "GIZLI" not in redact(text) and "komsu" in redact(text)


@pytest.mark.parametrize("text", OPEN.values(), ids=OPEN)
def test_open_value_of_a_named_pair_is_hidden_to_the_end(text):
    assert "GIZLI" not in redact(text)


@pytest.mark.parametrize("text", NOT_PAIRS)
def test_pair_is_made_only_inside_one_object(text):
    assert redact(text) == text


def test_known_limit_open_bracket_and_quote_before_the_pair_on_the_same_line():
    """Bilinen sınır (KAY3): aynı satırda önce kapanmamış ayraç, sonra kapanmamış çift tırnak; tırnak sırası kayar."""
    pair = '{"name":"password","value":"GIZLI"}'
    assert "GIZLI" in redact('if x { echo "a ' + pair)
    assert "GIZLI" not in redact('if x { echo "a\n' + pair) and "GIZLI" not in redact('echo "a ' + pair)


def test_only_the_value_of_the_pair_is_hidden_and_alarm_fields_stay():
    assert redact('[{"name":"password","value":"a"},{"name":"Accept","value":"json"}]') == (
        '[{"name":"password","value":***},{"name":"Accept","value":"json"}]')
    pair = {"error_code": "e1", "name": "password", "value": "GIZLI", "status": 400}
    assert redact(json.dumps(pair)) == '{"error_code": "e1", "name": "password", "value": ***, "status": 400}'
    line = _format("yanıt " + json.dumps(pair)[:-20], error_code="e2", status=401, body=str(pair))
    assert "GIZLI" not in json.dumps(line) and (line["error_code"], line["status"]) == ("e2", 401)


def test_self_referencing_and_deep_values_do_not_break_the_line():
    """StreamHandler `RecursionError`'ı yeniden yükseltir: log çağrısı isteği düşürmesin."""
    loop: dict = {"a": 1}
    loop |= {"kendisi": loop, "liste": [loop, loop]}
    deep: list = ["sığ"]
    for _ in range(5000):
        deep = [deep]
    line = _format("olay", detail=loop, deep=deep, error_code="x")
    assert line["detail"] == {"a": 1, "kendisi": TOO_DEEP, "liste": [TOO_DEEP, TOO_DEEP]}
    assert TOO_DEEP in json.dumps(line["deep"], ensure_ascii=False) and line["error_code"] == "x"
    shared = {"b": 1}
    assert _format("olay", detail=[shared, shared])["detail"] == [shared, shared]          # yineleme döngü değil


def test_harmless_and_non_text_field_names_stay():
    detail = {"error_code": "a", "max_tokens": 1, "status_code": 2, "api_key_id": "b", "barcode": "c", "estate": "d",
              "db.password_age": 3}
    assert _format("olay", detail={**detail, 5: "e", None: "f", ("a", 1): "g"})["detail"] == {
        **detail, "5": "e", "null": "f", "('a', 1)": "g"}


def test_traceback_hides_secrets_and_keeps_later_frames():
    def _inner():
        raise ValueError(_pem("PRIVATE KEY"))

    def _outer(**_):
        _inner()
    try:
        _outer(token={
            "a": 1})
    except ValueError as exc:
        line = _format_exc(exc)
    assert "MIIE" not in line["traceback"] and "in _inner" in line["traceback"]


def test_secret_spans_run_to_the_end_when_the_quote_is_open():
    for text in ('password = "iki kelime, devamı', "token: 'iki kelime; devamı", '{\\"secret\\":\\"iki kelime'):
        assert secret_spans(text)[-1][1] == len(text)
    assert secret_spans("error_code=ab max_tokens: 5 api_key_id=7 keys_per_tenant=3") == ()


def test_secret_names():
    for name in ("password", "dbPassword", "accessToken", "x-api-key", "API Key", "private_key", "passphrase",
                 "password2", "AWS_SECRET_ACCESS_KEY", "Şifre", "ŞİFRE", "Kullanıcı parolası"):
        assert is_secret_name(name), name
    for name in ("error_code", "max_tokens", "request_output_tokens", "api_key_id", "keys_per_tenant", "query", "code",
                 "public_key", "key", "access_key_id"):
        assert not is_secret_name(name), name

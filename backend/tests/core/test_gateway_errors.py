"""Model geçidi (LiteLLM) hata eşlemesinin tek tablosu (DZ4 adım 2, ADR-095; plan §C)."""
from __future__ import annotations

import httpx
import pytest

from hisar_core.errors import AppError, Shared
from hisar_core.gateway_errors import block_error, parse_block_message, raise_for_status, send

BUDGET = {"error": {"type": "budget_exceeded", "message": "Budget has been exceeded! team-1"}}
BLOCK = {"error": {"message": "Content blocked: pattern", "provider_specific_fields": {"pattern": "tckn"}}}
WORD = {"error": {"message": "Content blocked: word"}}
CONTEXT = {"error": {"type": "ContextWindowExceededError", "message": "maximum context length is 8192"}}


@pytest.mark.parametrize(("status", "body", "expected"), [
    (401, {}, ("chat_model_not_allowed", 403)),
    (403, {}, ("chat_model_not_allowed", 403)),
    (429, BUDGET, ("budget_exceeded", 429)),
    (429, {}, ("quota_exceeded", 429)),
    (408, {}, ("model_timeout", 504)),
    (504, {}, ("model_timeout", 504)),
    (400, CONTEXT, ("context_too_long", 400)),
    (500, CONTEXT, ("context_too_long", 400)),
    (503, {}, ("gateway_unavailable", 502)),
    (400, BLOCK, ("content_blocked", 400)),
    (400, BUDGET, ("budget_exceeded", 429)),
    (400, {"error": {"message": "Invalid model team-x"}}, ("gateway_rejected", 400)),
    (404, {}, ("gateway_rejected", 400)),
])
def test_one_table(status, body, expected):
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(status, json=body), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert (e.value.code, e.value.status) == expected
    assert "team" not in e.value.message                                # ham LiteLLM mesajı aktarılmaz


def test_ok_passes_and_denied_is_the_callers_code():
    raise_for_status(httpx.Response(200, json={}), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(401, json={}), denied=Shared.VOICE_MODEL_NOT_ALLOWED)
    assert (e.value.code, e.value.status) == ("voice_model_not_allowed", 403)


def test_guardrail_label_in_details_word_list_hidden():
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json=BLOCK), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.details == [{"field": "rule", "issue": "TCKN"}]
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json=WORD), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.details == [{"field": "rule", "issue": "word"}]


@pytest.mark.parametrize(("message", "label"), [
    ("Content blocked: TCKN", "TCKN"),                       # Koruma Servisi: kural etiketi iletide (KS adım 8)
    ("Content blocked: GUARD_THREAT", "GUARD_THREAT"),
    ("Content blocked: GUARD_TOPIC", "GUARD_TOPIC"),
    ("Content blocked: word", None),                         # kelime engeli: etiket yok, issue "word"
    ("Content blocked: keyword 'kartal' detected", None),     # içerik filtresi iletisi: gizli kelime aktarılmaz
    ("Content blocked", None),
])
def test_guardrail_label_from_message_when_pattern_is_absent(message, label):
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json={"error": {"message": message}}),
                         denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.code == "content_blocked"
    assert e.value.details == [{"field": "rule", "issue": label or "word"}]
    assert e.value.message.endswith(f"({label})") if label else e.value.message.endswith("takıldı")
    assert "kartal" not in e.value.message


@pytest.mark.parametrize(("message", "details"), [
    # KSD: Koruma Servisi iletisinin taraf eki `side` ayrıntısına; ileti metni değişmez
    ("Content blocked: TCKN (input)", [{"field": "rule", "issue": "TCKN"}, {"field": "side", "issue": "input"}]),
    ("Content blocked: GUARD_PROMPT_ATTACK (input)",
     [{"field": "rule", "issue": "GUARD_PROMPT_ATTACK"}, {"field": "side", "issue": "input"}]),
    ("Content blocked: GUARD_THREAT (output)",
     [{"field": "rule", "issue": "GUARD_THREAT"}, {"field": "side", "issue": "output"}]),
    ("Content blocked: word (output)", [{"field": "rule", "issue": "word"}, {"field": "side", "issue": "output"}]),
    ("Content blocked: TCKN", [{"field": "rule", "issue": "TCKN"}]),                 # eksiz eski biçim: taraf yok
    ("Content blocked: TCKN (both)", [{"field": "rule", "issue": "TCKN"}]),          # bilinmeyen ek: yalnızca ek düşer
    ("Content blocked: TCKN ()", [{"field": "rule", "issue": "TCKN"}]),
    ("Content blocked: TCKN (input) x", [{"field": "rule", "issue": "word"}]),       # sonda serbest metin: uymaz
])
def test_guardrail_side_suffix_in_details(message, details):
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json={"error": {"message": message}}),
                         denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.code == "content_blocked"
    assert e.value.details == details
    assert "input" not in e.value.message and "output" not in e.value.message


def test_content_filter_pattern_has_no_side():
    body = {"error": {"message": "Content blocked: pattern (input)", "provider_specific_fields": {"pattern": "iban"}}}
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json=body), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.details == [{"field": "rule", "issue": "IBAN"}]


def test_block_error_side_is_optional():
    assert block_error("TCKN").details == [{"field": "rule", "issue": "TCKN"}]
    assert block_error("", "input").details == [{"field": "rule", "issue": "word"}, {"field": "side", "issue": "input"}]
    assert block_error("TCKN", "output").message == block_error("TCKN").message


async def test_send_maps_timeout_and_transport_errors():
    def timeout(request):
        raise httpx.ReadTimeout("yavaş")

    def down(request):
        raise httpx.ConnectError("yok")

    for handler, code in ((timeout, "model_timeout"), (down, "gateway_unavailable")):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm") as http:
            with pytest.raises(AppError) as e:
                await send(http, http.build_request("POST", "/v1/chat/completions"))
        assert e.value.code == code


@pytest.mark.parametrize(("text", "parsed"), [
    # tek ayrıştırıcı (KSD inceleme YÜKSEK 1): harness ve `guardrail_block` aynı işlevi kullanır
    ("Content blocked: TCKN (input)", ("TCKN", "input", None)),
    ("Content blocked: GUARD_THREAT (output)", ("GUARD_THREAT", "output", None)),
    ("Content blocked: TCKN", ("TCKN", None, None)),                   # eksiz eski biçim
    ("Content blocked: word (output)", ("", "output", None)),          # kelime engeli: etiket boş
    ("Content blocked: word", ("", None, None)),
    ("Content blocked: TCKN (both)", ("TCKN", None, None)),            # bilinmeyen ek: etiket korunur
    ("Content blocked: TCKN ()", ("TCKN", None, None)),
    ("Content blocked: TCKN (input) x", None),                         # tam eşleşme
    # KYR: kurumun ret metni ": <metin>" ekiyle; taraf ekli ya da eksiz
    ("Content blocked: GUARD_TOPIC (input): Bu konuda yardımcı olamıyorum.",
     ("GUARD_TOPIC", "input", "Bu konuda yardımcı olamıyorum.")),
    ("Content blocked: GUARD_TOPIC: Bu konuda yardımcı olamıyorum.",
     ("GUARD_TOPIC", None, "Bu konuda yardımcı olamıyorum.")),
    ("Content blocked: word (output): Yanıt verilemiyor.", ("", "output", "Yanıt verilemiyor.")),
    ("Content blocked: TCKN (both): Metin.", ("TCKN", None, "Metin.")),                # bilinmeyen ek, metin kalır
    ("Content blocked: GUARD_X (input): Bkz. (İK) politikası: madde 3",                # metinde parantez ve iki nokta
     ("GUARD_X", "input", "Bkz. (İK) politikası: madde 3")),
    ("Content blocked: GUARD_X (input): " + "a" * 500, ("GUARD_X", "input", "a" * 500)),    # en çok 500
    ("Content blocked: GUARD_X (input): " + "a" * 501, None),
    ("Content blocked: GUARD_X (input): ", None),                      # boş metin biçime uymaz
    ("Content blocked: GUARD_X (input): satır\nsatır", None),          # tek satır
    ("Content blocked: keyword 'kartal' detected", None),
    ("Content blocked", None),
    ("x Content blocked: TCKN", None),
    ("Content blocked: " + "A" * 25, None),                            # etiket en çok 24
])
def test_parse_block_message(text, parsed):
    assert parse_block_message(text) == parsed


def test_block_error_with_tenant_refusal_carries_message_and_marker():
    """KYR: kurum metni varsa ileti odur, `details` sonunda `{message: tenant}` işareti; metin `details`'e girmez."""
    e = block_error("GUARD_TOPIC", "input", "Bu konuda yardımcı olamıyorum.")
    assert (e.code, e.status, e.message) == ("content_blocked", 400, "Bu konuda yardımcı olamıyorum.")
    assert e.details == [{"field": "rule", "issue": "GUARD_TOPIC"}, {"field": "side", "issue": "input"},
                         {"field": "message", "issue": "tenant"}]
    assert block_error("", None, "Metin.").details == [{"field": "rule", "issue": "word"},
                                                       {"field": "message", "issue": "tenant"}]
    for refusal in (None, ""):                         # metin yoksa bugünkü ileti ve işaretsiz ayrıntı
        e = block_error("TCKN", "output", refusal)
        assert e.message == block_error("TCKN").message
        assert {"field": "message", "issue": "tenant"} not in e.details


@pytest.mark.parametrize(("message", "text", "details"), [
    ("Content blocked: GUARD_TOPIC (input): Bu konuyu konuşamıyoruz.", "Bu konuyu konuşamıyoruz.",
     [{"field": "rule", "issue": "GUARD_TOPIC"}, {"field": "side", "issue": "input"},
      {"field": "message", "issue": "tenant"}]),
    ("Content blocked: word: Yanıt verilemiyor.", "Yanıt verilemiyor.",
     [{"field": "rule", "issue": "word"}, {"field": "message", "issue": "tenant"}]),
])
def test_gateway_block_with_tenant_refusal(message, text, details):
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json={"error": {"message": message}}),
                         denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert (e.value.code, e.value.message, e.value.details) == ("content_blocked", text, details)


def test_content_filter_pattern_ignores_refusal_text():
    body = {"error": {"message": "Content blocked: pattern (input): metin",
                      "provider_specific_fields": {"pattern": "iban"}}}
    with pytest.raises(AppError) as e:
        raise_for_status(httpx.Response(400, json=body), denied=Shared.CHAT_MODEL_NOT_ALLOWED)
    assert e.value.details == [{"field": "rule", "issue": "IBAN"}]
    assert e.value.message == "İleti kurumun koruma kuralına takıldı (IBAN)"

"""Sağlama koruyucusunun sentetik engeli (ADR-025 › 1): LiteLLM 200 + "Content blocked: X" döner; ajan akışında ve
ham aktarımda 400 content_blocked olur. Aynı metinle başlayıp devam eden gerçek cevap aynen akar."""
import json
from uuid import uuid4

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.litellm import LiteLLMGateway, _chunks, _raise_if_synthetic_block, _relay_checked
from modules.harness.domain.caller import CallerKey


def _sse(*contents: str, finish: str = "stop") -> list[bytes]:
    events = [{"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]}]
    events += [{"choices": [{"index": 0, "delta": {"content": c}, "finish_reason": None}]} for c in contents]
    events += [{"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]}]
    return [b"data: " + json.dumps(e).encode() + b"\n\n" for e in events] + [b"data: [DONE]\n\n"]


async def _aiter(parts):
    for p in parts:
        yield p


class _Stream(httpx.AsyncByteStream):
    def __init__(self, parts):
        self._parts = parts

    async def __aiter__(self):
        for p in self._parts:
            yield p


async def _collect(it):
    return [x async for x in it]


async def test_agent_stream_marker_only_is_blocked_with_label():
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(_sse("Content blocked: TCKN"))))
    assert e.value.code == "content_blocked" and e.value.message.endswith("(TCKN)")


async def test_agent_stream_marker_followed_by_text_flows_unchanged():
    chunks = await _collect(_chunks(_aiter(_sse("Content blocked: TCKN", " diye bir ileti görürsen İK'ya yaz."))))
    text = "".join((c["choices"][0]["delta"].get("content") or "") for c in chunks)
    assert text == "Content blocked: TCKN diye bir ileti görürsen İK'ya yaz."


async def test_agent_stream_normal_answer_flows():
    chunks = await _collect(_chunks(_aiter(_sse("Yıllık izin ", "14 gün."))))
    assert "".join((c["choices"][0]["delta"].get("content") or "") for c in chunks) == "Yıllık izin 14 gün."


async def test_relay_blocks_before_response_starts():
    r = httpx.Response(200, stream=_Stream(_sse("Content blocked: IBAN")))
    with pytest.raises(AppError) as e:
        await _relay_checked(r)
    assert e.value.message.endswith("(IBAN)") and r.is_closed


async def test_relay_passes_real_stream_byte_for_byte():
    parts = _sse("Content blocked: IBAN", " değil, gerçek cevap.")
    r = httpx.Response(200, stream=_Stream(parts))
    assert b"".join(await _collect(await _relay_checked(r))) == b"".join(parts)


async def test_relay_passes_tool_call_stream_byte_for_byte():
    """Düz model akışında araç çağrısı parçaları ham ve parça parça, baytı değişmeden geçer (KS sürüm 7: araç argümanı
    maskelenmez; ENGEL geçitte, akış sonu çerçevesiyle)."""
    call = {"index": 0, "id": "c1", "type": "function", "function": {"name": "kayit", "arguments": ""}}
    events = [{"choices": [{"index": 0, "delta": {"tool_calls": [call]}}]},
              {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": '{"t": "1'}}]}}]},
              {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "function": {"arguments": '0"}'}}]}}]},
              {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}]
    parts = [b"data: " + json.dumps(e).encode() + b"\n\n" for e in events] + [b"data: [DONE]\n\n"]
    r = httpx.Response(200, stream=_Stream(parts))
    assert b"".join(await _collect(await _relay_checked(r))) == b"".join(parts)


@pytest.mark.parametrize("label", ["GUARD_TEHDIT", "GUARD_NEFRET_AYRIMCILIK"])
async def test_semantic_guard_end_of_stream_block_is_content_blocked(label):
    """AK: anlamsal koruyucu cevabı akış sonunda engeller — metin aktıktan sonra LiteLLM'in hata çerçevesi (ölçüldü,
    1.103). Ajan bunu etiketiyle content_blocked'a çevirir; portal yarım cevabı kaldırıp engel iletisini gösterir."""
    error = {"error": {"message": f"Content blocked: {label}", "code": "400",
                       "provider_specific_fields": {"pattern": label}}}
    parts = _sse("Bir cevap")[:-2] + [b"data: " + json.dumps(error).encode() + b"\n\n", b"data: [DONE]\n\n"]
    seen = []
    with pytest.raises(AppError) as e:
        async for chunk in _chunks(_aiter(parts)):
            seen.append(chunk)
    assert e.value.code == "content_blocked" and e.value.details == [{"field": "rule", "issue": label}]
    assert seen                                              # metin akmıştı; geri çekme portalda


SIDE = {"field": "side", "issue": "input"}


async def test_marker_side_suffix_reaches_block_error_in_every_path():
    """KSD adım 2: "Content blocked: <ETİKET> (input|output)" eki her yolda `block_error`'a geçer (`side` ayrıntısı);
    eksiz eski biçimde `side` yok (yukarıdaki testler)."""
    rule = {"field": "rule", "issue": "TCKN"}
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(_sse("Content blocked: TCKN (input)"))))
    assert e.value.details == [rule, SIDE] and e.value.message.endswith("(TCKN)")
    r = httpx.Response(200, stream=_Stream(_sse("Content blocked: TCKN (input)")))
    with pytest.raises(AppError) as e:
        await _relay_checked(r)
    assert e.value.details == [rule, SIDE] and r.is_closed
    data = {"choices": [{"finish_reason": "content_filter", "message": {"content": "Content blocked: TCKN (input)"}}]}
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block(data)
    assert e.value.details == [rule, SIDE]
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block({"choices": [{"finish_reason": "content_filter",
                                                "message": {"content": "Content blocked: TCKN"}}]})
    assert e.value.details == [rule]


async def test_non_streamed_guard_block_carries_side_through_the_shared_mapping():
    """Akışsız engel (400) ortak eşlemeden (`raise_for_status`, adım 1) geçer: taraf `side` ayrıntısında."""
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"message": "Content blocked: GUARD_PROMPT_ATTACK (input)",
                                                   "code": "400"}})
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://litellm")
    with pytest.raises(AppError) as e:
        await LiteLLMGateway(client).complete(CallerKey("sk-test", uuid4(), None), {"model": "m", "messages": []})
    assert e.value.details == [{"field": "rule", "issue": "GUARD_PROMPT_ATTACK"}, SIDE]


@pytest.mark.parametrize(("message", "details"), [
    ("Content blocked: GUARD_TEHDIT (output)", [{"field": "rule", "issue": "GUARD_TEHDIT"},
                                                {"field": "side", "issue": "output"}]),
    ("Content blocked: GUARD_TEHDIT (both)", [{"field": "rule", "issue": "GUARD_TEHDIT"}]),   # bilinmeyen ek: taraf yok
])
async def test_end_of_stream_block_frame_side_suffix(message, details):
    error = {"error": {"message": message, "code": "400"}}
    parts = _sse("Bir cevap")[:-2] + [b"data: " + json.dumps(error).encode() + b"\n\n", b"data: [DONE]\n\n"]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(parts)))
    assert e.value.code == "content_blocked" and e.value.details == details


@pytest.mark.parametrize("content", ["Content blocked: TCKN (both)", "Content blocked: TCKN ()"])
async def test_unknown_side_suffix_is_still_a_block_with_its_label_in_every_synthetic_path(content):
    """Yönetici kararı KSD adım 2: bilinmeyen ekli sentetik engel yine engel; etiket kalır, taraf yok (adım 1 kuralı)."""
    rule = [{"field": "rule", "issue": "TCKN"}]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(_sse(content))))
    assert e.value.details == rule
    r = httpx.Response(200, stream=_Stream(_sse(content)))
    with pytest.raises(AppError) as e:
        await _relay_checked(r)
    assert e.value.details == rule and r.is_closed
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block({"choices": [{"finish_reason": "content_filter", "message": {"content": content}}]})
    assert e.value.details == rule


async def test_free_text_after_the_suffix_is_not_a_marker_in_any_synthetic_path():
    """Ekten sonra serbest metin: işaret değil (bugünkü gibi) — akışta cevap aynen akar; içerik filtresi bitişli tek
    seferlik yanıtta engel yine engel ama etiket uymayan metinden alınmaz (`word`)."""
    content = "Content blocked: TCKN (input) diye bir ileti"
    chunks = await _collect(_chunks(_aiter(_sse(content))))
    assert "".join((c["choices"][0]["delta"].get("content") or "") for c in chunks) == content
    parts = _sse(content)
    assert b"".join(await _collect(await _relay_checked(httpx.Response(200, stream=_Stream(parts))))) == b"".join(parts)
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block({"choices": [{"finish_reason": "content_filter", "message": {"content": content}}]})
    assert e.value.details == [{"field": "rule", "issue": "word"}]


WORD = [{"field": "rule", "issue": "word"}]


@pytest.mark.parametrize(("marker", "details"), [
    ("Content blocked: word (output)", [*WORD, {"field": "side", "issue": "output"}]),
    ("Content blocked: word", WORD),
    ("Content blocked: Kurum_Kalibi (input)", [{"field": "rule", "issue": "Kurum_Kalibi"}, SIDE]),
])
async def test_lowercase_labels_and_word_match_the_shared_mapping_in_every_path(marker, details):
    """Yönetici kararı KSD adım 12 (B1): etiket kümesi `hisar_core` ile aynı (`[A-Za-z0-9_]{1,24}`); kelime engeli
    (`word`) akışsız yolla aynı ayrıntıyı üretir (`rule=word` + taraf), ileti etiketsiz. Sentetik yollar ve akış hata
    çerçevesi."""
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(_sse(marker))))
    assert e.value.details == details
    r = httpx.Response(200, stream=_Stream(_sse(marker)))
    with pytest.raises(AppError) as e:
        await _relay_checked(r)
    assert e.value.details == details
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block({"choices": [{"finish_reason": "content_filter", "message": {"content": marker}}]})
    assert e.value.details == details
    frame = {"error": {"message": marker, "code": "400"}}
    parts = _sse("Bir cevap")[:-2] + [b"data: " + json.dumps(frame).encode() + b"\n\n"]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(parts)))
    assert e.value.details == details
    if details[0]["issue"] == "word":
        assert e.value.message == "İleti kurumun koruma kuralına takıldı"           # kelime / etiket yazılmaz


async def test_unshaped_block_frame_stays_unlabelled_and_never_names_the_word():
    """Biçime uymayan engel iletisi (içerik filtresinin kelime iletisi) akış hata çerçevesinde etiketsiz kalır; gizli
    kelime ayrıntıya ya da iletiye girmez (ADR-019)."""
    frame = {"error": {"message": "Content blocked: keyword 'kartal' detected", "code": "400"}}
    parts = _sse("Bir cevap")[:-2] + [b"data: " + json.dumps(frame).encode() + b"\n\n"]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(parts)))
    assert e.value.code == "content_blocked" and not e.value.details and "kartal" not in e.value.message


REFUSAL = "Bu konuda yardımcı olamıyorum (BT destek hattı: 1234)."
TENANT = {"field": "message", "issue": "tenant"}


@pytest.mark.parametrize(("marker", "details"), [
    (f"Content blocked: GUARD_TOPIC (input): {REFUSAL}", [{"field": "rule", "issue": "GUARD_TOPIC"}, SIDE, TENANT]),
    (f"Content blocked: word (output): {REFUSAL}", [*WORD, {"field": "side", "issue": "output"}, TENANT]),
])
async def test_tenant_refusal_in_every_streamed_and_synthetic_path(marker, details):
    """KYR adım 14: kurumun ret metinli engel iletisi ("…: <metin>", ADR-104 Ek 6 madde 4) her yolda (akış hata
    çerçevesi, akış başındaki işaret, ham aktarım, içerik filtresi bitişli yanıt) `message` = kurumun metni ve
    `details` sonunda `{field: message, issue: tenant}`; kelime engelinde etiket yine yazılmaz."""
    frame = {"error": {"message": marker, "code": "400"}}
    parts = _sse("Bir cevap")[:-2] + [b"data: " + json.dumps(frame).encode() + b"\n\n"]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(parts)))
    errors = [e.value]
    with pytest.raises(AppError) as e:
        await _collect(_chunks(_aiter(_sse(marker))))
    errors.append(e.value)
    r = httpx.Response(200, stream=_Stream(_sse(marker)))
    with pytest.raises(AppError) as e:
        await _relay_checked(r)
    errors.append(e.value)
    assert r.is_closed
    with pytest.raises(AppError) as e:
        _raise_if_synthetic_block({"choices": [{"finish_reason": "content_filter", "message": {"content": marker}}]})
    errors.append(e.value)
    assert [(x.code, x.message, x.details) for x in errors] == [("content_blocked", REFUSAL, details)] * 4

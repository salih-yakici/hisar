"""Sağlama koruyucusunun sentetik engeli (ADR-025 › 1): LiteLLM 200 + "Content blocked: X" döner; ajan akışında ve
ham aktarımda 400 content_blocked olur. Aynı metinle başlayıp devam eden gerçek cevap aynen akar."""
import json

import httpx
import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.litellm import _chunks, _relay_checked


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

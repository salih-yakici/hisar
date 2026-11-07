"""Ses geçidi (ADR-088): LiteLLM ses uçlarına kurum anahtarıyla; hata eşlemesi ham geçit mesajını aktarmaz."""
import httpx
import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_audio import LiteLLMAudio


def _audio(handler):
    return LiteLLMAudio(httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://litellm"), 5.0)


async def test_transcription_is_multipart_with_the_callers_key():
    def handler(request):
        assert request.url.path == "/v1/audio/transcriptions"
        assert request.headers["authorization"] == "Bearer sk-kurum"
        body = request.content
        assert b'name="model"\r\n\r\nhisar-whisper' in body and b'name="language"\r\n\r\ntr' in body
        assert b'filename="a.wav"' in body
        return httpx.Response(200, json={"text": "merhaba"})
    body, media = await _audio(handler).transcribe("sk-kurum", "hisar-whisper", b"RIFF", "a.wav", "audio/wav",
                                                   {"language": "tr"})
    assert body == b'{"text":"merhaba"}' and media == "application/json"


async def test_speech_streams_and_closes():
    def handler(request):
        assert request.url.path == "/v1/audio/speech" and b'"model":"hisar-voxcpm2"' in request.content
        return httpx.Response(200, content=b"RIFFdata", headers={"content-type": "audio/wav"})
    stream = await _audio(handler).speech("sk-kurum", "hisar-voxcpm2", {"input": "Merhaba", "voice": "default"})
    assert stream.media_type == "audio/wav" and b"".join([c async for c in stream.chunks]) == b"RIFFdata"
    await stream.aclose()


@pytest.mark.parametrize("status,body,code", [
    (401, {"error": {"message": "team-x not allowed to access model hisar-voxcpm2"}}, "voice_model_not_allowed"),
    (429, {"error": {"type": "budget_exceeded", "message": "Budget has been exceeded! team-x"}}, "budget_exceeded"),
    (400, {"error": {"message": "Budget has been exceeded! team-x"}}, "budget_exceeded"),
    (429, {"error": {"message": "rate limit"}}, "quota_exceeded"),
    (500, {"error": {"message": "boom"}}, "gateway_unavailable"),
    (400, {"error": {"message": "Invalid voice 'x' team-x"}}, "gateway_rejected"),
])
async def test_gateway_errors_are_mapped_without_raw_messages(status, body, code):
    audio = _audio(lambda request: httpx.Response(status, json=body))
    for call in (audio.speech("k", "m", {"input": "a"}), audio.transcribe("k", "m", b"x", "a.wav", "audio/wav", {})):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == code and "team-x" not in e.value.message


async def test_unreachable_gateway_is_502():
    def handler(request):
        raise httpx.ConnectError("yok")
    with pytest.raises(AppError) as e:
        await _audio(handler).speech("k", "m", {"input": "a"})
    assert e.value.code == "gateway_unavailable"

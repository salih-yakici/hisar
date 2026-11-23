"""Whisper yazıya dökme bağdaştırıcısı (ADR-088; geçit: inference `AudioGateway`)."""
from __future__ import annotations

from modules.inference.contract import AudioGateway
from modules.voice.contract import Transcript, TranscriptionRequest


class WhisperTranscriber:
    """Whisper (vLLM v0.30, OpenAI uyumlu transkripsiyon): dil, ipucu metni. vLLM srt / vtt'yi reddeder; verbose_json
    her zaman segment zamanlarıyla döner (avg_logprob dahil), kelime zamanı yok — `timestamp_granularities`
    iletilmez."""
    family = "whisper"
    formats = ("json", "text", "verbose_json")
    granularities = ("segment",)

    def __init__(self, gateway: AudioGateway, model: str) -> None:
        self._gateway, self._model = gateway, model

    async def transcribe(self, key: str, request: TranscriptionRequest) -> Transcript:
        fields: dict[str, str | list[str]] = {"response_format": request.response_format}
        if request.language:
            fields["language"] = request.language
        if request.prompt:
            fields["prompt"] = request.prompt
        if request.temperature is not None:
            fields["temperature"] = str(request.temperature)
        body, media_type = await self._gateway.transcribe(key, self._model, request.audio, request.filename,
                                                          request.content_type, fields)
        return Transcript(body, media_type)

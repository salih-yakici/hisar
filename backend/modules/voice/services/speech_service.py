"""Ses hizmeti (ADR-088): kurum kısıtı, ses kataloğu ve ailenin bağdaştırıcısı. Genel API (voice-service) bunu
kullanır; portal (S2) ve ses ajanı (S6) da aynı servisten geçer — sözlük, rıza, filigran, denetim buraya eklenir."""
from __future__ import annotations

from dataclasses import replace

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.contract import AudioStream
from modules.platform.contract import ApiKeyIdentity, TenantLimits
from modules.voice.contract import (
    Availability,
    Normalized,
    SpeechRequest,
    Transcript,
    TranscriptionRequest,
    Voice,
)
from modules.voice.domain.normalize import normalize as to_spoken
from modules.voice.domain.requests import check_speech, check_text, check_transcription
from modules.voice.domain.voices import CatalogVoice, for_family
from modules.voice.ports import Synthesizer, Transcriber

_STT_OFF = ("speech_unavailable", 503, "Konuşmadan yazıya hizmeti bu kurulumda kapalı (stt rolü tanımlı değil)")
_TTS_OFF = ("speech_unavailable", 503, "Yazıdan sese hizmeti bu kurulumda kapalı (tts rolü tanımlı değil)")


class SpeechService:
    def __init__(self, transcriber: Transcriber | None, synthesizer: Synthesizer | None, voices: list[CatalogVoice],
                 limits: TenantLimits) -> None:
        self._transcriber, self._synthesizer, self._limits = transcriber, synthesizer, limits
        # Açılışta bir kez: TTS ailesinin sesleri (varsayılan ses yoksa süreç açılmaz)
        self._voices = for_family(voices, synthesizer.family) if synthesizer else {}

    def availability(self) -> Availability:
        return Availability(self._transcriber is not None, self._synthesizer is not None)

    def voices(self) -> list[Voice]:
        return [v.voice for v in self._voices.values()]

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        check_text(text, await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS))
        return to_spoken(text)

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript:
        if self._transcriber is None:
            raise AppError(*_STT_OFF)
        max_bytes = await self._limits.get(caller.tenant_id, Limit.STT_FILE_MAX_BYTES)
        check_transcription(request, self._transcriber.formats, max_bytes, self._transcriber.granularities)
        return await self._transcriber.transcribe(caller.key, request)

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest) -> AudioStream:
        if self._synthesizer is None:
            raise AppError(*_TTS_OFF)
        voice = self._voices.get(request.voice)
        if voice is None:
            raise AppError("unknown_voice", 422, f"Ses bulunamadı: {request.voice!r} — GET /v1/audio/voices",
                           details=[{"field": "voice", "issue": "unknown"}])
        max_chars = await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS)
        check_speech(request, self._synthesizer.formats, max_chars)
        if request.normalize:           # sınır özgün metne; okunuş modele gider (ADR-088 eki)
            request = replace(request, text=to_spoken(request.text).spoken)
        return await self._synthesizer.synthesize(caller.key, request, voice.engine_voice)

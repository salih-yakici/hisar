"""Ses hizmeti (ADR-088): kurum kısıtı, ses kataloğu, kurum sözlüğü (S3) ve ailenin bağdaştırıcısı. Genel API
(voice-service) bunu kullanır; portal (S2) ve ses ajanı (S6) da aynı servisten geçer — sözlük, rıza, filigran, denetim
buraya eklenir."""
from __future__ import annotations

from dataclasses import replace
from uuid import UUID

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
from modules.voice.domain.lexicon import whisper_prompt
from modules.voice.domain.normalize import normalize as to_spoken
from modules.voice.domain.requests import PROMPT_MAX_CHARS, check_speech, check_text, check_transcription
from modules.voice.domain.voices import CatalogVoice, for_family
from modules.voice.ports import LexiconSource, Synthesizer, Transcriber, VoiceRecord, VoiceStore
from modules.voice.services.speakers import SpeakerSync

_STT_OFF = ("speech_unavailable", 503, "Konuşmadan yazıya hizmeti bu kurulumda kapalı (stt rolü tanımlı değil)")
_TTS_OFF = ("speech_unavailable", 503, "Yazıdan sese hizmeti bu kurulumda kapalı (tts rolü tanımlı değil)")


class SpeechService:
    def __init__(self, transcriber: Transcriber | None, synthesizer: Synthesizer | None, voices: list[CatalogVoice],
                 limits: TenantLimits, lexicon: LexiconSource | None = None, library: VoiceStore | None = None,
                 speakers: SpeakerSync | None = None) -> None:
        self._transcriber, self._synthesizer, self._limits, self._lexicon = transcriber, synthesizer, limits, lexicon
        self._library, self._speakers = library, speakers
        # Açılışta bir kez: TTS ailesinin sesleri (varsayılan ses yoksa süreç açılmaz)
        self._voices = for_family(voices, synthesizer.family) if synthesizer else {}

    def availability(self) -> Availability:
        return Availability(self._transcriber is not None, self._synthesizer is not None)

    async def voices(self, caller: ApiKeyIdentity) -> list[Voice]:
        presets = [v.voice for v in self._voices.values()]
        if self._library is None or self._speakers is None or self._synthesizer is None:
            return presets
        clones = [_clone(r) for r in await self._library.approved(caller.tenant_id) if _allowed(r, caller)]
        return presets + clones

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        check_text(text, await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS))
        return to_spoken(text, await self._entries(caller))

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript:
        if self._transcriber is None:
            raise AppError(*_STT_OFF)
        max_bytes = await self._limits.get(caller.tenant_id, Limit.STT_FILE_MAX_BYTES)
        check_transcription(request, self._transcriber.formats, max_bytes, self._transcriber.granularities)
        prompt = whisper_prompt(await self._entries(caller), request.prompt, PROMPT_MAX_CHARS)
        return await self._transcriber.transcribe(caller.key, replace(request, prompt=prompt))

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest, preview: bool = False) -> AudioStream:
        if self._synthesizer is None:
            raise AppError(*_TTS_OFF)
        preset = self._voices.get(request.voice)
        clone = None if preset else await self._clone_record(caller, request.voice, preview)
        max_chars = await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS)
        check_speech(request, self._synthesizer.formats, max_chars)
        if request.normalize:           # sınır özgün metne; okunuş modele gider (ADR-088 eki)
            request = replace(request, text=to_spoken(request.text, await self._entries(caller)).spoken)
        if clone is not None:           # durum her istekte okundu (geri çekme anında); ad defterde yoksa yüklenir
            await self._speakers.ensure(clone.engine_voice, clone.sample_key, clone.profile.id)
            return await self._synthesizer.synthesize(caller.key, request, clone.engine_voice)
        return await self._synthesizer.synthesize(caller.key, request, preset.engine_voice)

    async def _clone_record(self, caller: ApiKeyIdentity, voice: str, preview: bool) -> VoiceRecord:
        """Kurum sesi (S4): kimliği UUID. Çağıranın izni yoksa ya da ses yoksa unknown_voice (varlığı sızmaz);
        askıda / geri çekilmişse voice_unavailable. Önizleme onay bekleyeni de kabul eder (yalnızca portal)."""
        unknown = AppError("unknown_voice", 422, f"Ses bulunamadı: {voice!r} — GET /v1/audio/voices",
                           details=[{"field": "voice", "issue": "unknown"}])
        try:
            voice_id = UUID(voice)
        except ValueError:
            raise unknown from None
        record = await self._library.record(caller.tenant_id, voice_id) if self._library else None
        if record is None or not _allowed(record, caller) or record.profile.status in ("draft", "consent_pending"):
            raise unknown
        usable = ("approved", "approval_pending") if preview else ("approved",)
        if record.profile.status not in usable or not record.engine_voice or self._speakers is None:
            raise AppError("voice_unavailable", 409, "Bu ses kullanıma kapalı (onay bekliyor, askıda ya da geri "
                                                     "çekildi)")
        return record

    async def _entries(self, caller: ApiKeyIdentity):
        return await self._lexicon.entries(caller.tenant_id) if self._lexicon else []


def _allowed(record: VoiceRecord, caller: ApiKeyIdentity) -> bool:
    """Portal üyesi (anahtar meta verisinde kişi; yalnızca master key yazar) her zaman; API anahtarı, liste doluysa
    yalnızca listedeki adla (portalda görünen ad: LiteLLM takma adı "<kurum>/<ad>"ın ad kısmı)."""
    keys = record.profile.allowed_keys
    alias = caller.alias or ""
    return not keys or bool(caller.metadata.get("user")) or alias.split("/", 1)[-1] in keys


def _clone(record: VoiceRecord) -> Voice:
    p = record.profile
    return Voice(str(p.id), p.name, p.description, (), "tr", kind="clone")

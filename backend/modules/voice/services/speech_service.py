"""Ses hizmeti (ADR-088): kurum kısıtı, ses kataloğu, kurum sözlüğü (S3) ve ailenin bağdaştırıcısı. Genel API
(voice-service) bunu kullanır; portal (S2) ve ses ajanı (S6) da aynı servisten geçer — sözlük, rıza, filigran, denetim
buraya eklenir.

Filigran (S4b): model WAV üretir, kurumun kodu gömülür, istenen biçime filigran servisi kodlar; seslendirme kaydı
yazılmadan ses dönmez. Servis yoksa ses verilmez (watermark_unavailable)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.inference.contract import AudioStream
from modules.platform.contract import ApiKeyIdentity, TenantLimits
from modules.voice.contract import (
    Availability,
    Detection,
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
from modules.voice.domain.watermark import MATCH_LIMIT, actor, channel, origin, tenant_code, tolerance_ms
from modules.voice.ports import (
    LexiconSource,
    SynthesisEntry,
    SynthesisLog,
    Synthesizer,
    Transcriber,
    VoiceRecord,
    VoiceStore,
    Watermarker,
)
from modules.voice.services.speakers import SpeakerSync

_STT_OFF = ("speech_unavailable", 503, "Konuşmadan yazıya hizmeti bu kurulumda kapalı (stt rolü tanımlı değil)")
_TTS_OFF = ("speech_unavailable", 503, "Yazıdan sese hizmeti bu kurulumda kapalı (tts rolü tanımlı değil)")
_WM_OFF = ("watermark_unavailable", 503, "Ses filigran servisi bu kurulumda tanımlı değil (WATERMARK_URL); ses "
                                         "filigransız verilmez")


class SpeechService:
    def __init__(self, transcriber: Transcriber | None, synthesizer: Synthesizer | None, voices: list[CatalogVoice],
                 limits: TenantLimits, lexicon: LexiconSource | None = None, library: VoiceStore | None = None,
                 speakers: SpeakerSync | None = None, watermarker: Watermarker | None = None,
                 syntheses: SynthesisLog | None = None) -> None:
        self._transcriber, self._synthesizer, self._limits, self._lexicon = transcriber, synthesizer, limits, lexicon
        self._library, self._speakers = library, speakers
        self._watermarker, self._syntheses = watermarker, syntheses
        # Açılışta bir kez: TTS ailesinin sesleri (varsayılan ses yoksa süreç açılmaz)
        self._voices = for_family(voices, synthesizer.family) if synthesizer else {}

    def availability(self) -> Availability:
        return Availability(self._transcriber is not None, self._synthesizer is not None)

    async def voices(self, caller: ApiKeyIdentity) -> list[Voice]:
        registry = self._speakers is not None and self._speakers.available
        presets = [v.voice for v in self._voices.values() if v.sample_audio is None or registry]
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
        if self._watermarker is None or self._syntheses is None:
            raise AppError(*_WM_OFF)
        preset = self._voices.get(request.voice)
        clone = None if preset else await self._clone_record(caller, request.voice, preview)
        max_chars = await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS)
        check_speech(request, self._synthesizer.formats, max_chars)
        chars = len(request.text)
        if request.normalize:           # sınır özgün metne; okunuş modele gider (ADR-088 eki)
            request = replace(request, text=to_spoken(request.text, await self._entries(caller)).spoken)
        if clone is not None:           # durum her istekte okundu (geri çekme anında); ad defterde yoksa yüklenir
            await self._speakers.ensure(clone.engine_voice, clone.sample_key, clone.profile.id)
        elif preset.sample_audio is not None:   # örnekli hazır ses: örnek katalogdan, ilk kullanımda deftere
            if self._speakers is None:
                raise AppError("speech_unavailable", 503, "Bu ses bu kurulumda seslendirilemez")
            await self._speakers.ensure_preset(preset.engine_voice, preset.sample_audio)
        engine_voice = clone.engine_voice if clone is not None else preset.engine_voice
        audio = await _collect(await self._synthesizer.synthesize(
            caller.key, replace(request, response_format="wav"), engine_voice))
        marked = await self._watermarker.embed(audio, tenant_code(caller.tenant_id), request.response_format)
        await self._syntheses.record(caller.tenant_id, SynthesisEntry(
            request.voice, clone.profile.id if clone is not None else None,
            clone.profile.name if clone is not None else preset.voice.name,
            channel(caller, preview), actor(caller), chars, marked.duration_ms))
        return AudioStream(marked.media_type, _once(marked.audio), _nothing)

    async def detect(self, caller: ApiKeyIdentity, audio: bytes) -> Detection:
        if self._watermarker is None:
            raise AppError(*_WM_OFF)
        if not audio:
            raise AppError("validation_error", 422, "Ses dosyası boş")
        max_bytes = await self._limits.get(caller.tenant_id, Limit.STT_FILE_MAX_BYTES)
        if len(audio) > max_bytes:
            raise AppError("audio_too_large", 413, f"Ses dosyası en fazla {max_bytes} bayt")
        reading = await self._watermarker.read(audio)
        where = origin(caller.tenant_id, reading.probability, reading.code, reading.duration_ms)
        matches = ()
        if where == "tenant" and self._syntheses is not None:
            matches = tuple(await self._syntheses.near_duration(
                caller.tenant_id, reading.duration_ms, tolerance_ms(reading.duration_ms), MATCH_LIMIT))
        return Detection(where != "none", round(reading.probability, 2), where, reading.duration_ms, matches)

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
    return Voice(str(p.id), p.name, p.description, (), "tr", kind="clone", gender=p.gender)


async def _collect(stream: AudioStream) -> bytes:
    """Modelin sesi tamamen alınır (iz bütün sese gömülür); bağlantı her durumda bırakılır."""
    try:
        return b"".join([chunk async for chunk in stream.chunks])
    finally:
        await stream.aclose()


async def _once(data: bytes) -> AsyncIterator[bytes]:
    yield data


async def _nothing() -> None:
    return None

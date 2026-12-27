"""Ses hizmeti (ADR-088): kurum kısıtı, ses kataloğu, kurum sözlüğü (S3) ve ailenin bağdaştırıcısı. Genel API
(voice-service) bunu kullanır; portal (S2) ve ses ajanı (S6) da aynı servisten geçer — sözlük, rıza, filigran, denetim
buraya eklenir.

Filigran (S4b): model WAV üretir, kurumun kodu gömülür, istenen biçime filigran servisi kodlar; seslendirme kaydı
yazılmadan ses dönmez. Servis yoksa ses verilmez (watermark_disabled; ulaşılamazsa watermark_unavailable)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.ratelimit import PER_HOUR, RateBucket
from modules.inference.contract import AudioStream, SpeechStreamer
from modules.platform.contract import ApiKeyIdentity, TenantLimits
from modules.voice.contract import (
    Availability,
    Detection,
    Normalized,
    SpeechRequest,
    SynthesisChannel,
    Transcript,
    TranscriptionRequest,
    Voice,
    VoiceKind,
    VoiceStatus,
    may_use_voice,
)
from modules.voice.domain.lexicon import whisper_prompt
from modules.voice.domain.normalize import normalize as to_spoken
from modules.voice.domain.requests import PROMPT_MAX_CHARS, check_speech, check_text, check_transcription
from modules.voice.domain.voices import SAMPLE_TEXT, CatalogVoice, clone_id, for_family, voice_id
from modules.voice.domain.watermark import MATCH_LIMIT, actor, channel, origin, tenant_code, tolerance_ms
from modules.voice.ports import (
    CentralLexiconSource,
    LexiconSource,
    RateLimiter,
    SynthesisEntry,
    SynthesisLog,
    Synthesizer,
    Transcriber,
    VoiceRecord,
    VoiceStore,
    Watermarker,
)
from modules.voice.services.speakers import SpeakerSync

_STT_OFF = ("speech_disabled", 503, "Konuşmadan yazıya hizmeti bu kurulumda kapalı (stt rolü tanımlı değil)")
_TTS_OFF = ("speech_disabled", 503, "Yazıdan sese hizmeti bu kurulumda kapalı (tts rolü tanımlı değil)")
_WM_OFF = ("watermark_disabled", 503, "Ses filigran servisi bu kurulumda tanımlı değil (WATERMARK_URL); ses "
                                      "filigransız verilmez")
LISTEN_BUCKET = RateBucket("voice-preview", PER_HOUR, "voice_previews_per_hour")    # kişi başına (kurum + kişi)


@dataclass(frozen=True)
class _Prepared:
    """Seslendirmeye hazır istek: modelin ses adı, görünen ad, kurum sesi kimliği ve açık bağdaştırıcılar."""
    request: SpeechRequest
    chars: int                          # özgün metnin karakter sayısı (okunuştan önce)
    engine_voice: str
    name: str
    voice_id: UUID | None
    synthesizer: Synthesizer
    watermarker: Watermarker
    syntheses: SynthesisLog


@dataclass(frozen=True)
class _Clone:
    """Kullanılabilir kurum sesi: modeldeki adı ve kayıt defteri var (`_clone_record` denetler)."""
    record: VoiceRecord
    engine_voice: str
    speakers: SpeakerSync


class SpeechService:
    def __init__(self, transcriber: Transcriber | None, synthesizer: Synthesizer | None, voices: list[CatalogVoice],
                 limits: TenantLimits, lexicon: LexiconSource | None = None, library: VoiceStore | None = None,
                 speakers: SpeakerSync | None = None, watermarker: Watermarker | None = None,
                 syntheses: SynthesisLog | None = None, streamer: SpeechStreamer | None = None,
                 central: CentralLexiconSource | None = None, limiter: RateLimiter | None = None) -> None:
        self._central = central             # merkezi sözlük (ADR-088 ek): önbellekli, yalnızca seslendirme
        self._transcriber, self._synthesizer, self._limits, self._lexicon = transcriber, synthesizer, limits, lexicon
        self._library, self._speakers = library, speakers
        self._watermarker, self._syntheses, self._streamer = watermarker, syntheses, streamer
        self._limiter = limiter             # dinleme sınırı (GSS); yalnız portal bağlar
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

    async def usable(self, caller: ApiKeyIdentity, voice: str) -> bool:
        try:
            voice_id = UUID(voice)
        except ValueError:
            return True             # hazır ses (katalog adı): grup kısıtı yok; geçerliliği seslendirmede
        record = await self._library.record(caller.tenant_id, voice_id) if self._library else None
        return record is not None and _allowed(record, caller)

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        check_text(text, await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS))
        return to_spoken(text, await self._entries(caller), await self._central_terms())

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript:
        if self._transcriber is None:
            raise AppError(*_STT_OFF)
        max_bytes = await self._limits.get(caller.tenant_id, Limit.STT_FILE_MAX_BYTES)
        check_transcription(request, self._transcriber.formats, max_bytes, self._transcriber.granularities)
        prompt = whisper_prompt(await self._entries(caller), request.prompt, PROMPT_MAX_CHARS)
        return await self._transcriber.transcribe(caller.key, replace(request, prompt=prompt))

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest, *, preview: bool = False) -> AudioStream:
        p = await self._prepare(caller, request, preview=preview)
        return await self._render(caller, p, channel(caller, preview=preview))

    async def listen(self, caller: ApiKeyIdentity, voice: str) -> AudioStream:
        """Dinleme (GSS, security şart 8, 10–12): sayaç önce. Hazır seste katalog örneği (istek değeri yalnız açılışta
        yüklenen sözlükte aranır, dosya yoluna girmez); örneksiz hazır ses ve kimlik olmayan değer unknown_voice
        (rastgele konuşmacı üreten yol dinlemeden açılmaz). Kurum sesinde onay bekleyen kabul edilmez
        (`_clone_record(preview=False)`); kayıt kanalı yine `preview`."""
        if self._limiter is None:
            raise RuntimeError("ses dinleme sınırlayıcısı bağlanmadı (SpeechService limiter)")
        per_hour = await self._limits.get(caller.tenant_id, Limit.VOICE_PREVIEWS_PER_HOUR)
        if not await self._limiter.hit(LISTEN_BUCKET.key(caller.tenant_id, actor(caller)), per_hour,
                                       LISTEN_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Saatlik ses dinleme sınırı doldu; biraz sonra dene")
        if self._synthesizer is None:
            raise AppError(*_TTS_OFF)
        preset = self._voices.get(voice)
        if preset is not None and preset.sample_audio is not None:
            return AudioStream("audio/wav", _once(preset.sample_audio), _nothing)
        if clone_id(voice) is None:
            raise _unknown(voice)
        p = await self._prepare(caller, SpeechRequest(SAMPLE_TEXT, voice), preview=False)
        return await self._render(caller, p, SynthesisChannel.PREVIEW)

    async def _render(self, caller: ApiKeyIdentity, p: _Prepared, channel_name: str) -> AudioStream:
        """Hazır isteğin seslendirmesi: model WAV, kurumun filigranı, seslendirme kaydı; ses tamamı hazır olunca."""
        audio = await _collect(await p.synthesizer.synthesize(
            caller.key, replace(p.request, response_format="wav"), p.engine_voice))
        marked = await p.watermarker.embed(audio, tenant_code(caller.tenant_id), p.request.response_format)
        await p.syntheses.record(caller.tenant_id, SynthesisEntry(
            p.request.voice, p.voice_id, p.name, channel_name, actor(caller), p.chars, marked.duration_ms))
        return AudioStream(marked.media_type, _once(marked.audio), _nothing)

    async def synthesize_stream(self, caller: ApiKeyIdentity, request: SpeechRequest) -> AudioStream:
        """Akışlı seslendirme (ADR-089 ek 4): ses modelden parça parça (ilk parça hemen), her parça filigranlanıp
        iletilir; seslendirme kaydı akış bitince. Yalnızca pcm. Bütçe önceden: anahtarın bütçesi bitmişse akış
        açılmaz (bu yolda LiteLLM yok; harcama seslendirme kaydından)."""
        if self._streamer is None:
            raise AppError("streaming_unavailable", 409, "Akışlı seslendirme bu kurulumda kapalı; stream olmadan iste")
        if request.response_format != "pcm":
            raise AppError("validation_error", 422, "Akışlı seslendirme yalnızca pcm verir",
                           details=[{"field": "response_format", "issue": "stream_requires_pcm"}])
        if caller.budget_exhausted:
            raise AppError("budget_exceeded", 429, "Anahtarın bütçesi doldu")
        p = await self._prepare(caller, request, preview=False)
        streamer, code = self._streamer, tenant_code(caller.tenant_id)
        rate = streamer.rate

        async def chunks() -> AsyncIterator[bytes]:
            total = 0
            async for part in rechunk(streamer.stream(p.request.text, p.engine_voice, p.request.speed), rate):
                total += len(part)
                yield await p.watermarker.embed_pcm(part, code, rate)
            await p.syntheses.record(caller.tenant_id, SynthesisEntry(
                p.request.voice, p.voice_id, p.name, channel(caller, preview=False), actor(caller), p.chars,
                round(total / 2 * 1000 / rate)))
        return AudioStream("audio/pcm", chunks(), _nothing)

    async def _prepare(self, caller: ApiKeyIdentity, request: SpeechRequest, *, preview: bool) -> _Prepared:
        """Ortak hazırlık: ses (hazır / kurum sesi), sınır, okunuş, modelin kayıt defteri."""
        synthesizer, watermarker, syntheses = self._synthesizer, self._watermarker, self._syntheses
        if synthesizer is None:
            raise AppError(*_TTS_OFF)
        if watermarker is None or syntheses is None:
            raise AppError(*_WM_OFF)
        request = replace(request, voice=voice_id(request.voice))          # eski kimlik eşanlamlı (§15 madde 35)
        preset = self._voices.get(request.voice)
        clone = None if preset else await self._clone_record(caller, request.voice, preview=preview)
        max_chars = await self._limits.get(caller.tenant_id, Limit.TTS_INPUT_CHARS)
        check_speech(request, synthesizer.formats, max_chars)
        chars = len(request.text)
        if request.normalize:           # sınır özgün metne; okunuş modele gider (ADR-088 eki)
            request = replace(request, text=to_spoken(request.text, await self._entries(caller),
                                                                 await self._central_terms()).spoken)
        if clone is not None:           # durum her istekte okundu (geri çekme anında); ad defterde yoksa yüklenir
            record = clone.record
            await clone.speakers.ensure(clone.engine_voice, record.sample_key, record.profile.id)
            return _Prepared(request, chars, clone.engine_voice, record.profile.name, record.profile.id,
                             synthesizer, watermarker, syntheses)
        if preset is None:              # `_clone_record` ya kurum sesini döner ya da hata verir
            raise AppError("unknown_voice", 422, f"Ses bulunamadı: {request.voice!r}")
        if preset.sample_audio is not None:   # örnekli hazır ses: örnek katalogdan, ilk kullanımda deftere
            if self._speakers is None:
                raise AppError("speech_disabled", 503, "Bu ses bu kurulumda seslendirilemez")
            await self._speakers.ensure_preset(preset.engine_voice, preset.sample_audio)
        return _Prepared(request, chars, preset.engine_voice, preset.voice.name, None, synthesizer, watermarker,
                         syntheses)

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

    async def _clone_record(self, caller: ApiKeyIdentity, voice: str, *, preview: bool) -> _Clone:
        """Kurum sesi (S4): kimliği UUID. Çağıranın izni yoksa ya da ses yoksa unknown_voice (varlığı sızmaz);
        askıda / geri çekilmişse voice_unavailable. Önizleme onay bekleyeni de kabul eder (yalnızca portal)."""
        try:
            voice_id = UUID(voice)
        except ValueError:
            raise _unknown(voice) from None
        record = await self._library.record(caller.tenant_id, voice_id) if self._library else None
        if (record is None or not _allowed(record, caller)
                or record.profile.status in (VoiceStatus.DRAFT, VoiceStatus.CONSENT_PENDING)):
            raise _unknown(voice)
        usable = ("approved", "approval_pending") if preview else ("approved",)
        if record.profile.status not in usable or not record.engine_voice or self._speakers is None:
            raise AppError("voice_unavailable", 409, "Bu ses kullanıma kapalı (onay bekliyor, askıda ya da geri "
                                                     "çekildi)")
        return _Clone(record, record.engine_voice, self._speakers)

    async def _central_terms(self):
        return await self._central.terms() if self._central else []

    async def _entries(self, caller: ApiKeyIdentity):
        return await self._lexicon.entries(caller.tenant_id) if self._lexicon else []


def _unknown(voice: str) -> AppError:
    """Bilinmeyen ya da çağırana kapalı ses: tek biçim (varlığı sızmaz; iletide yalnız istekteki kimlik)."""
    return AppError("unknown_voice", 422, f"Ses bulunamadı: {voice!r} — GET /v1/audio/voices",
                    details=[{"field": "voice", "issue": "unknown"}])


def _allowed(record: VoiceRecord, caller: ApiKeyIdentity) -> bool:
    """Kullanır kuralı (YT3 K9, `may_use_voice`): portal kişisi ses grupsuzsa ya da grubu kesişiyorsa; API anahtarı
    anahtar listesiyle (gruplu seste yalnızca adı açıkça listedeyse)."""
    return may_use_voice(record.profile.allowed_groups, record.profile.allowed_keys, caller)


def _clone(record: VoiceRecord) -> Voice:
    p = record.profile
    return Voice(str(p.id), p.name, p.description, (), "tr", kind=VoiceKind.CLONE, gender=p.gender)


async def _collect(stream: AudioStream) -> bytes:
    """Modelin sesi tamamen alınır (iz bütün sese gömülür); bağlantı her durumda bırakılır."""
    try:
        return b"".join([chunk async for chunk in stream.chunks])
    finally:
        await stream.aclose()


# Akış parçası: ilki kısa (ilk ses hemen; ~0,2 sn), sonrakiler ~0,5 sn (filigran parça başına; çalan sesten hızlı)
FIRST_S, NEXT_S = 0.2, 0.5
SAMPLE_BYTES = 2            # 16 bit PCM örneği


async def rechunk(parts: AsyncIterator[bytes], rate: int, first_s: float = FIRST_S,
                  next_s: float = NEXT_S) -> AsyncIterator[bytes]:
    """Modelin parçalarını filigrana uygun boyda birleştirir (16 bit örnek sınırında); kalan sonda."""
    buf, target = bytearray(), _bytes(first_s, rate)
    async for part in parts:
        buf += part
        while len(buf) >= target:
            yield bytes(buf[:target])
            del buf[:target]
            target = _bytes(next_s, rate)
    if len(buf) >= SAMPLE_BYTES:
        yield bytes(buf[: len(buf) - len(buf) % SAMPLE_BYTES])


def _bytes(seconds: float, rate: int) -> int:
    return int(seconds * rate) * SAMPLE_BYTES


async def _once(data: bytes) -> AsyncIterator[bytes]:
    yield data


async def _nothing() -> None:
    return None

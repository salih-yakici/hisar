"""voice sözleşmesi (ANAYASA §2, B2; ADR-088): hizmet olarak STT / TTS.

Kod model adını bilmez: `stt` / `tts` rolleri `infra/models.toml`'dan, modele özgü farklar ailenin bağdaştırıcısında
(`ports.Transcriber` / `ports.Synthesizer`, `models.toml` `family`). Genel API (voice-service), ileride portal (S2) ve
ses ajanı (harness, S6) aynı sözleşmeyi kullanır: sözlük, rıza, filigran ve denetim tek yoldan uygulanır.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from modules.inference.contract import AudioStream
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract.values import (
    ConsentStatus,
    LexiconKind,
    SynthesisChannel,
    VoiceGender,
    VoiceKind,
    VoiceProfileKind,
    VoiceStatus,
    VoiceTag,
)

TRANSCRIPT_FORMATS = ("json", "text", "srt", "verbose_json", "vtt")      # OpenAI biçimleri (model ailesi daraltır)
TIMESTAMP_GRANULARITIES = ("word", "segment")                          # yalnızca verbose_json ile
DEFAULT_VOICE = "default"                                              # katalogda her zaman bulunan ses
CALL_VOICE = "duru"                                                    # görüşme sesi (GSS; örnekli, for_family)


@dataclass(frozen=True)
class Voice:
    """Seçilebilen ses (dışarıya görünen); modeldeki karşılığı (`engine_voice`) dışarı verilmez. `kind`: preset
    (katalog) · clone (kurum sesi, S4; `id` sesin UUID'si)."""
    id: str
    name: str
    description: str
    tags: tuple[VoiceTag, ...]
    language: str
    kind: VoiceKind = VoiceKind.PRESET
    gender: VoiceGender | None = None        # hazır seste tını (VOICE_GENDERS); kurum sesinde yok


@dataclass(frozen=True)
class TranscriptionRequest:
    audio: bytes
    filename: str
    content_type: str
    response_format: str = "json"
    language: str | None = None             # ISO 639-1; boşsa model algılar
    prompt: str | None = None               # yazım ipucu (kurum kelimeleri; S3 sözlüğü buraya eklenir)
    temperature: float | None = None
    timestamps: tuple[str, ...] = ()


@dataclass(frozen=True)
class Transcript:
    body: bytes                              # istenen biçimde (json / text / srt / vtt / verbose_json)
    media_type: str


@dataclass(frozen=True)
class SpeechRequest:
    text: str
    voice: str = DEFAULT_VOICE
    response_format: str = "wav"
    speed: float = 1.0
    normalize: bool = True                   # Türkçe okunuş (rakam, tutar, tarih, kısaltma); False → metin olduğu gibi
    instructions: str | None = None          # ses tarifi / üslup (OpenAI `instructions`); modelin desteğine bağlı


@dataclass(frozen=True)
class Change:
    """Okunuşa çevrilen parça (önizlemede işaretlenir)."""
    start: int                  # özgün metinde
    end: int
    original: str
    spoken: str
    source: str = "rule"        # rule: Türkçe okunuş kuralı ya da merkezi sözlük · lexicon: kurum sözlüğü


@dataclass(frozen=True)
class Normalized:
    text: str                   # özgün
    spoken: str                 # okunuş (modele giden)
    changes: tuple[Change, ...]


SYNTHESIS_CHANNELS = tuple(SynthesisChannel)
DETECT_ORIGINS = ("tenant", "other", "unknown", "none")   # iz bu kurumun · başka Hisar kurumunun · kodu okunamadı · yok


@dataclass(frozen=True)
class Synthesis:
    """Seslendirme kaydı (S4b; metin ve ses yok): `voice` hazır sesin kimliği ya da kurum sesinin UUID'si, `actor`
    API anahtarının adı ya da portal kullanıcısının kimliği."""
    id: UUID
    voice: str
    voice_name: str
    channel: SynthesisChannel
    actor: str
    chars: int
    duration_ms: int
    created_at: datetime


@dataclass(frozen=True)
class Detection:
    """"Bu ses bizde mi üretildi?" (S4b). `probability`: sesin izli kısmının payı (0–1); `origin` DETECT_ORIGINS.
    İz kanıt değil: ağır işlenmiş seste kaybolabilir, kod 16 bit (başka kurumla çakışma olasılığı düşük, sıfır değil).
    `matches`: iz bu kurumunsa süresi yakın son seslendirmeler."""
    watermarked: bool
    probability: float
    origin: str
    duration_ms: int
    matches: tuple[Synthesis, ...] = ()


LEXICON_KINDS = tuple(LexiconKind)


@dataclass(frozen=True)
class LexiconEntry:
    """Kurum sözlüğü kaydı (S3): seslendirmede ve yazıya dökmede API, stüdyo ve ses ajanında aynı yoldan."""
    id: UUID
    kind: LexiconKind
    term: str
    reading: str | None                      # yalnızca tts
    case_sensitive: bool = False
    note: str | None = None
    created_by: str | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class LexiconInput:
    kind: LexiconKind
    term: str
    reading: str | None = None
    case_sensitive: bool = False
    note: str | None = None


class Lexicon(Protocol):
    """Sözlük yönetimi (portal; owner/admin yazar). Hata: lexicon_entry_exists (409), lexicon_limit_reached (409),
    not_found (404), validation_error (422)."""

    async def list(self, tenant_id: UUID, kind: str | None = None) -> list[LexiconEntry]: ...

    async def add(self, tenant_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry: ...

    async def update(self, tenant_id: UUID, entry_id: UUID, entry: LexiconInput, actor: str) -> LexiconEntry: ...

    async def delete(self, tenant_id: UUID, entry_id: UUID, actor: str) -> None: ...


CENTRAL_DOMAINS = ("abbreviation", "organization", "finance", "law", "unit", "technology", "word")


@dataclass(frozen=True)
class CentralEntry:
    """Merkezi sözlük kaydı (ADR-088 ek): bütün kurumlarda geçerli, yalnızca seslendirme; operatör yönetir, kurum
    görmez. `stem`: kök — çekimli biçimi de yakalar ("rica" → "ricası")."""
    id: UUID
    term: str
    reading: str
    case_sensitive: bool
    stem: bool
    domain: str
    updated_by: str
    updated_at: datetime


@dataclass(frozen=True)
class CentralInput:
    term: str
    reading: str
    case_sensitive: bool = True
    stem: bool = False
    domain: str = "abbreviation"


class CentralLexiconAdmin(Protocol):
    """Merkezi sözlük yönetimi (operatör konsolu, ops-api); seslendirmede önbellekten okunur (en geç bir dakikada)."""

    async def list(self) -> list[CentralEntry]: ...

    async def add(self, entry: CentralInput, actor: str) -> CentralEntry: ...

    async def update(self, entry_id: UUID, entry: CentralInput, actor: str) -> CentralEntry: ...

    async def delete(self, entry_id: UUID, actor: str) -> None: ...


@dataclass(frozen=True)
class Availability:
    stt: bool
    tts: bool


# Kurum sesi (S4a, ADR-088 eki): durum makinesi; onaylayan isteyenden farklı (dört göz)
VOICE_STATUSES = tuple(VoiceStatus)
CONSENT_STATUSES = tuple(ConsentStatus)


@dataclass(frozen=True)
class ConsentState:
    """Son rıza bağlantısının durumu (portal; sır ve cümle burada yok)."""
    status: ConsentStatus
    expires_at: datetime
    score: float | None = None
    decided_at: datetime | None = None


@dataclass(frozen=True)
class VoiceProfile:
    id: UUID
    name: str
    description: str
    owner_name: str                          # ses sahibi (kişisel veri)
    status: VoiceStatus
    allowed_keys: tuple[str, ...]            # boş: kurumun bütün anahtarları
    requested_by: str
    approved_by: str | None
    sample_seconds: float | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None = None
    revoked_at: datetime | None = None
    consent: ConsentState | None = None
    kind: VoiceProfileKind = VoiceProfileKind.CLONE
    gender: VoiceGender | None = None        # tasarlanmış seste tını (VOICE_GENDERS)
    allowed_groups: tuple[str, ...] = ()     # portalda kullanabilen gruplar (YT3 K9); boş = voice.use taşıyan herkes


@dataclass(frozen=True)
class VoiceDraft:
    name: str
    owner_name: str
    description: str = ""
    allowed_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConsentLink:
    """Ses sahibine iletilen bağlantının sırrı: yalnızca oluşturulduğunda bir kez görünür."""
    token: str
    expires_at: datetime


@dataclass(frozen=True)
class ConsentView:
    """Rıza sayfasının gösterdiği (girişsiz; ses sahibinin cihazı)."""
    tenant_name: str
    voice_name: str
    owner_name: str
    consent_text: str
    consent_version: str
    phrase: str                              # sesli okunacak doğrulama cümlesi
    status: ConsentStatus                    # pending · verified
    expires_at: datetime
    sample_min_seconds: int
    sample_max_seconds: int
    attempts_left: int


@dataclass(frozen=True)
class PhraseCheck:
    passed: bool
    score: float                             # 0–1: duyulan ile beklenen cümlenin kelime benzerliği
    heard: str                               # yazıya dökülen (ses sahibine gösterilir)
    attempts_left: int


class VoiceLibrary(Protocol):
    """Kurum sesleri (portal; okuma üye, yazma owner/admin — yetki bileşimde). Hata: not_found (404),
    voice_exists (409), voice_limit_reached (409), invalid_voice_state (409), four_eyes_required (409),
    validation_error (422)."""

    async def list(self, tenant_id: UUID) -> list[VoiceProfile]: ...

    async def get(self, tenant_id: UUID, voice_id: UUID) -> VoiceProfile: ...

    async def create(self, tenant_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile: ...

    async def update(self, tenant_id: UUID, voice_id: UUID, draft: VoiceDraft, actor: str) -> VoiceProfile: ...

    async def invite(self, tenant_id: UUID, voice_id: UUID, actor: str) -> ConsentLink:
        """Yeni rıza bağlantısı (öncekiler geçersiz) → consent_pending."""
        ...

    async def approve(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile: ...

    async def suspend(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile: ...

    async def resume(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile: ...

    async def revoke(self, tenant_id: UUID, voice_id: UUID, actor: str) -> VoiceProfile:
        """Her yerde anında kapanır; örnek kayıt ve rıza kaydı silinir, modelin kayıt defterinden çıkar."""
        ...

    async def delete(self, tenant_id: UUID, voice_id: UUID, actor: str) -> None:
        """Yalnızca taslak, rıza bekleyen ya da geri çekilmiş ses."""
        ...

    async def usage(self, tenant_id: UUID, voice_id: UUID, limit: int) -> list[Synthesis]:
        """Sesin son seslendirmeleri (S4b; yeniden eskiye). Ses yoksa not_found."""
        ...

    async def set_access(self, tenant_id: UUID, voice_id: UUID, groups: list[str], actor: str) -> VoiceProfile:
        """Kullanır grupları (YT3 K9; çağıranda voice.library.manage): boş = herkes, en çok `resource_groups_max`;
        denetim `voice.access`. Kural `may_use_voice`."""
        ...


@dataclass(frozen=True)
class DesignCandidate:
    """"Aday üret" ile üretilen yapay ses (1 saat geçerli; dinlenir, biri seçilip kurum sesi yapılır)."""
    id: UUID
    seconds: float


class VoiceDesign(Protocol):
    """Ses tasarlama: model rastgele sesler üretir (tarif kutusu yok — VoxCPM2 vLLM-Omni'de tarifi okumuyor), kullanıcı
    dinleyip birini seçer, ad ve tını verir; ses kurum sesi olarak onay bekler (dört göz). Rıza adımı yok: ses
    kimsenin değil. Hata: design_limit (429; voice_design_candidates_per_hour), not_found (aday yok ya da süresi
    doldu), voice_limit_reached / voice_exists (409), validation_error (422) ve ses hizmetinin kodları."""

    async def candidates(self, caller: ApiKeyIdentity, actor: str, count: int,
                         prompt: str | None = None) -> list[DesignCandidate]:
        """`prompt`: isteğe bağlı ses tarifi (deneysel; modele `instructions` olarak gider, etkisi modele bağlı)."""
        ...

    async def candidate_audio(self, tenant_id: UUID, candidate_id: UUID) -> bytes: ...

    async def create(self, tenant_id: UUID, candidate_id: UUID, draft: VoiceDraft, gender: str,
                     actor: str) -> VoiceProfile: ...


class Consent(Protocol):
    """Ses sahibinin rıza akışı (girişsiz, bağlantının sırrıyla). Hata: consent_link_invalid (404; süresi dolmuş,
    kullanılmış ya da yok — ayrım verilmez), phrase_not_verified (409), voice_sample_invalid (422) ve ses hizmetinin
    kodları."""

    async def view(self, token: str) -> ConsentView: ...

    async def verify(self, token: str, audio: bytes) -> PhraseCheck:
        """Doğrulama cümlesinin kaydı (WAV) yazıya dökülür ve karşılaştırılır; kayıt rıza kanıtı olarak saklanır."""
        ...

    async def complete(self, token: str, sample: bytes) -> None:
        """Rıza + örnek kayıt (WAV) → sesin durumu approval_pending; bağlantı kullanılmış olur."""
        ...

    async def decline(self, token: str) -> None: ...


class Speech(Protocol):
    """Ses işlemleri kurum anahtarıyla (ADR-009). Hata AppError: speech_disabled (503), validation_error (422),
    audio_too_large (413), text_too_long (413), unknown_voice (422), voice_unavailable (409; kurum sesi askıda ya da
    geri çekildi), watermark_disabled (503) / watermark_unavailable (502; iz gömülemezse ses verilmez),
    unreadable_audio (422) ve geçidin kodları."""

    def availability(self) -> Availability: ...

    async def voices(self, caller: ApiKeyIdentity) -> list[Voice]:
        """Hazır sesler + çağıranın kullanabileceği onaylı kurum sesleri (S4)."""
        ...

    async def usable(self, caller: ApiKeyIdentity, voice: str) -> bool:
        """Ses çağırana açık mı (YT3 K9): hazır ses (katalog adı) her zaman; kurum sesi (kimlik) `may_use_voice`,
        yoksa False. Geçerlilik ve durum (onay, askı) seslendirmede ayrıca denetlenir."""
        ...

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        """Seslendirmede kullanılacak okunuş (model çağrısı yok)."""
        ...

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript: ...

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest, *, preview: bool = False) -> AudioStream:
        """`preview`: onay bekleyen kurum sesi de (yalnızca portalın yönetici önizlemesi; genel API geçmez). Çıktıya
        kurumun filigranı gömülür ve seslendirme kaydı yazılır (S4b); ses tamamı hazır olunca tek parça döner."""
        ...

    async def listen(self, caller: ApiKeyIdentity, voice: str) -> AudioStream:
        """"Dinle" (GSS): sabit metin; hazır seste katalog örneği, onaylı kurum sesinde filigranlı seslendirme. Kişi
        başına saatlik sınır: rate_limited (429); unknown_voice (422; örneksiz ses dahil), voice_unavailable (409)."""
        ...

    async def synthesize_stream(self, caller: ApiKeyIdentity, request: SpeechRequest) -> AudioStream:
        """Akışlı (ADR-089 ek 4): pcm parçaları ilk parça hemen, her parça filigranlı; kayıt akış bitince. Hata:
        streaming_unavailable (409), budget_exceeded (429), validation_error (422, pcm dışı)."""
        ...

    async def detect(self, caller: ApiKeyIdentity, audio: bytes) -> Detection:
        """Seste Hisar filigranı var mı, varsa bu kurumun mu (S4b). Dosya sınırı stt_file_max_bytes."""
        ...

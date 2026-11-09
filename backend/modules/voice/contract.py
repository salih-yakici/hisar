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

from modules.inference.contract import AudioStream  # noqa: F401 — sözleşmenin parçası (TTS çıktısı)
from modules.platform.contract import ApiKeyIdentity

TRANSCRIPT_FORMATS = ("json", "text", "srt", "verbose_json", "vtt")      # OpenAI biçimleri (model ailesi daraltır)
TIMESTAMP_GRANULARITIES = ("word", "segment")                          # yalnızca verbose_json ile
VOICE_TAGS = ("cagri_merkezi", "duyuru", "anlatim")                    # ses kataloğu kullanım alanları
DEFAULT_VOICE = "varsayilan"                                           # katalogda her zaman bulunan ses
VOICE_GENDERS = ("kadin", "erkek")                                     # hazır sesin ses tınısı (seçicide gösterilir)


@dataclass(frozen=True)
class Voice:
    """Seçilebilen ses (dışarıya görünen); modeldeki karşılığı (`engine_voice`) dışarı verilmez. `kind`: preset
    (katalog) · clone (kurum sesi, S4; `id` sesin UUID'si)."""
    id: str
    name: str
    description: str
    tags: tuple[str, ...]
    language: str
    kind: str = "preset"
    gender: str | None = None                # hazır seste kadin · erkek (VOICE_GENDERS); kurum sesinde yok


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
    source: str = "rule"        # rule: Türkçe okunuş kuralı · lexicon: kurum sözlüğü


@dataclass(frozen=True)
class Normalized:
    text: str                   # özgün
    spoken: str                 # okunuş (modele giden)
    changes: tuple[Change, ...]


SYNTHESIS_CHANNELS = ("api", "studio", "preview")     # S4b: seslendirme kaydının kanalı
DETECT_ORIGINS = ("tenant", "other", "unknown", "none")   # iz bu kurumun · başka Hisar kurumunun · kodu okunamadı · yok


@dataclass(frozen=True)
class Synthesis:
    """Seslendirme kaydı (S4b; metin ve ses yok): `voice` hazır sesin kimliği ya da kurum sesinin UUID'si, `actor`
    API anahtarının adı ya da portal kullanıcısının kimliği."""
    id: UUID
    voice: str
    voice_name: str
    channel: str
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


# --- Toplu transkripsiyon ve analiz (S5) --------------------------------------------------------------------------
BATCH_APP = "hisar-voice"                      # DBOS uygulaması (voice-worker)
BATCH_QUEUE = "voice-batch"
BATCH_WORKFLOW = "voice.batch"
BATCH_STATUSES = ("draft", "waiting_window", "queued", "running", "done", "failed", "canceled")
BATCH_OPEN = ("draft", "waiting_window", "queued", "running")
ITEM_STATUSES = ("pending", "done", "failed", "canceled")
SENTIMENTS = ("olumlu", "notr", "olumsuz")
BATCH_QUESTIONS_MAX = 5


@dataclass(frozen=True)
class BatchDraft:
    name: str
    language: str | None = "tr"              # ISO 639-1; None → model algılar
    questions: tuple[str, ...] = ()          # kurumun her kayıt için sorduğu sorular (ör. "Müşteri iptal istedi mi?")
    night: bool = False                      # gece penceresinde işle


@dataclass(frozen=True)
class BatchItem:
    id: UUID
    filename: str
    size: int
    status: str                              # ITEM_STATUSES
    error_code: str | None
    duration_s: float | None
    summary: str | None
    sentiment: str | None                    # SENTIMENTS
    topics: tuple[str, ...]
    answers: tuple[tuple[str, str], ...]     # (soru, cevap)
    truncated: bool                          # transkript analiz sınırını aştı, kesildi
    processed_at: datetime | None


@dataclass(frozen=True)
class Batch:
    id: UUID
    name: str
    channel: str                             # api · portal
    status: str                              # BATCH_STATUSES
    language: str | None
    questions: tuple[str, ...]
    night: bool
    created_by: str                          # API anahtarının adı ya da portal kullanıcısı
    files: int
    done: int
    failed: int
    error_code: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    not_before: datetime | None              # gece penceresi: bundan önce başlamaz


class Batches(Protocol):
    """Toplu transkripsiyon (S5). Taslak oluştur → dosya ekle (her biri stt_file_max_bytes) → başlat (anahtar
    şifrelenir, iş kuyruğa) → işçi kayıt kayıt yazıya döker ve analiz eder. Hata AppError: not_found (404),
    batch_limit / batch_file_limit (409), invalid_batch_state (409), validation_error (422), audio_too_large (413),
    speech_unavailable (503)."""

    async def create(self, tenant_id: UUID, draft: BatchDraft, channel: str, actor: str) -> Batch: ...

    async def add_file(self, tenant_id: UUID, batch_id: UUID, filename: str, content_type: str,
                       audio: bytes) -> BatchItem: ...

    async def start(self, tenant_id: UUID, batch_id: UUID, key: str, actor: str = "") -> Batch:
        """`key`: işin çağrı anahtarı (API: müşterinin anahtarı; portal: kişi adına toplu iş anahtarı)."""
        ...

    async def list(self, tenant_id: UUID, actor: str | None = None) -> list[Batch]:
        """`actor` verilirse yalnızca onun işleri (API anahtarı kendi işlerini görür)."""
        ...

    async def get(self, tenant_id: UUID, batch_id: UUID) -> tuple[Batch, list[BatchItem]]: ...

    async def transcript(self, tenant_id: UUID, batch_id: UUID, item_id: UUID) -> dict:
        """Kaydın transkripti (verbose_json: text, segments, duration)."""
        ...

    async def cancel(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> Batch: ...

    async def delete(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> None:
        """Bitmiş, iptal edilmiş ya da taslak iş; ses, transkript ve satırlar silinir."""
        ...


LEXICON_KINDS = ("tts", "stt")     # tts: yazılış → okunuş; stt: tanınacak kelime (Whisper ipucu)


@dataclass(frozen=True)
class LexiconEntry:
    """Kurum sözlüğü kaydı (S3): seslendirmede ve yazıya dökmede API, stüdyo ve ses ajanında aynı yoldan."""
    id: UUID
    kind: str
    term: str
    reading: str | None                      # yalnızca tts
    case_sensitive: bool = False
    note: str | None = None
    created_by: str | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class LexiconInput:
    kind: str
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


@dataclass(frozen=True)
class Availability:
    stt: bool
    tts: bool


# Kurum sesi (S4a, ADR-088 eki): durum makinesi; onaylayan isteyenden farklı (dört göz)
VOICE_STATUSES = ("draft", "consent_pending", "approval_pending", "approved", "suspended", "revoked")
CONSENT_STATUSES = ("pending", "verified", "accepted", "declined", "expired")


@dataclass(frozen=True)
class ConsentState:
    """Son rıza bağlantısının durumu (portal; sır ve cümle burada yok)."""
    status: str
    expires_at: datetime
    score: float | None = None
    decided_at: datetime | None = None


@dataclass(frozen=True)
class VoiceProfile:
    id: UUID
    name: str
    description: str
    owner_name: str                          # ses sahibi (kişisel veri)
    status: str
    allowed_keys: tuple[str, ...]            # boş: kurumun bütün anahtarları
    requested_by: str
    approved_by: str | None
    sample_seconds: float | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None = None
    revoked_at: datetime | None = None
    consent: ConsentState | None = None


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
    status: str                              # pending · verified (cümle doğrulandı, örnek bekleniyor)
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
    """Ses işlemleri kurum anahtarıyla (ADR-009). Hata AppError: speech_unavailable (503), validation_error (422),
    audio_too_large (413), text_too_long (413), unknown_voice (422), voice_unavailable (409; kurum sesi askıda ya da
    geri çekildi), watermark_unavailable (503; iz gömülemezse ses verilmez), unreadable_audio (422) ve geçidin
    kodları."""

    def availability(self) -> Availability: ...

    async def voices(self, caller: ApiKeyIdentity) -> list[Voice]:
        """Hazır sesler + çağıranın kullanabileceği onaylı kurum sesleri (S4)."""
        ...

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        """Seslendirmede kullanılacak okunuş (model çağrısı yok)."""
        ...

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript: ...

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest, preview: bool = False) -> AudioStream:
        """`preview`: onay bekleyen kurum sesi de (yalnızca portalın yönetici önizlemesi; genel API geçmez). Çıktıya
        kurumun filigranı gömülür ve seslendirme kaydı yazılır (S4b); ses tamamı hazır olunca tek parça döner."""
        ...

    async def detect(self, caller: ApiKeyIdentity, audio: bytes) -> Detection:
        """Seste Hisar filigranı var mı, varsa bu kurumun mu (S4b). Dosya sınırı stt_file_max_bytes."""
        ...

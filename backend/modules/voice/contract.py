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


@dataclass(frozen=True)
class Voice:
    """Kataloğun sesi (dışarıya görünen); modeldeki karşılığı (`engine_voice`) dışarı verilmez."""
    id: str
    name: str
    description: str
    tags: tuple[str, ...]
    language: str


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


class Speech(Protocol):
    """Ses işlemleri kurum anahtarıyla (ADR-009). Hata AppError: speech_unavailable (503), validation_error (422),
    audio_too_large (413), text_too_long (413), unknown_voice (422) ve geçidin kodları."""

    def availability(self) -> Availability: ...

    def voices(self) -> list[Voice]: ...

    async def normalize(self, caller: ApiKeyIdentity, text: str) -> Normalized:
        """Seslendirmede kullanılacak okunuş (model çağrısı yok)."""
        ...

    async def transcribe(self, caller: ApiKeyIdentity, request: TranscriptionRequest) -> Transcript: ...

    async def synthesize(self, caller: ApiKeyIdentity, request: SpeechRequest) -> AudioStream: ...

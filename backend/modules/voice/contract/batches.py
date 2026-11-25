"""voice sözleşmesi — toplu transkripsiyon ve analiz (SES S5). `modules.voice.contract` buradan yeniden dışa verir."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from hisar_core.processes import VOICE_APP
from modules.voice.contract.values import Sentiment

# --- Toplu transkripsiyon ve analiz (S5) --------------------------------------------------------------------------
BATCH_APP = VOICE_APP                          # DBOS uygulaması (voice-worker)
BATCH_QUEUE = "voice.batch"
BATCH_WORKFLOW = "voice.batch"
BATCH_CLASS = "voice.batch"                    # DBOS sınıf adı (ADR-096)


class BatchStatus(StrEnum):
    DRAFT = "draft"
    WAITING_WINDOW = "waiting_window"
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELED = "canceled"


class ItemStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    CANCELED = "canceled"


class BatchChannel(StrEnum):
    API = "api"
    PORTAL = "portal"


BATCH_STATUSES = tuple(BatchStatus)
BATCH_OPEN = (BatchStatus.DRAFT, BatchStatus.WAITING_WINDOW, BatchStatus.QUEUED, BatchStatus.RUNNING)
ITEM_STATUSES = tuple(ItemStatus)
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
    status: ItemStatus
    error_code: str | None
    duration_s: float | None
    summary: str | None
    sentiment: Sentiment | None              # SENTIMENTS
    topics: tuple[str, ...]
    answers: tuple[tuple[str, str], ...]     # (soru, cevap)
    truncated: bool                          # transkript analiz sınırını aştı, kesildi
    processed_at: datetime | None


@dataclass(frozen=True)
class Batch:
    id: UUID
    name: str
    channel: BatchChannel
    status: BatchStatus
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
    queue_disabled (503)."""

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

    async def transcript(self, tenant_id: UUID, batch_id: UUID, item_id: UUID) -> dict[str, Any]:
        """Kaydın transkripti (verbose_json: text, segments, duration)."""
        ...

    async def cancel(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> Batch: ...

    async def delete(self, tenant_id: UUID, batch_id: UUID, actor: str = "") -> None:
        """Bitmiş, iptal edilmiş ya da taslak iş; ses, transkript ve satırlar silinir."""
        ...

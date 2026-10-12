"""ingest-worker'ın dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from hisar_core.embeddings import EmbeddingUnavailable  # noqa: F401 — port sözleşmesinin parçası
from hisar_core.limits import Limit
from ingest_worker.domain.chunking import Chunk


@dataclass(frozen=True)
class ClaimedDocument:
    id: UUID
    collection_id: UUID
    filename: str
    object_key: str
    version: int
    acl_groups: tuple[str, ...]
    attempts: int


@dataclass(frozen=True)
class SweepCandidate:
    id: UUID
    collection_id: UUID
    version: int
    status: str
    attempts: int


class DocumentJobs(Protocol):
    """Tek kiracı bağlamında (RLS) doküman işleri."""

    async def claim(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        """pending → processing (deneme +1). Sürüm eskiyse, satır yoksa veya başkası aldıysa None."""
        ...

    async def active_chunk_count(self, exclude_document: UUID) -> int: ...

    async def complete(self, doc: ClaimedDocument, chunks: list[Chunk], embeddings: list[list[float]],
                       page_count: int | None, embedding_model: str) -> bool:
        """Yeni sürümün parçaları eklenir, eski sürümlerinkiler silinir, durum ready — TEK işlemde.
        Bu arada doküman silindiyse veya sürüm değiştiyse False (iş sessizce biter)."""
        ...

    async def fail(self, doc: ClaimedDocument, code: str) -> None: ...

    async def back_to_pending(self, doc: ClaimedDocument) -> None:
        """Geçici hata (gömme yanıtsız): yeniden denemede tekrar alınabilsin."""
        ...

    async def sweep_candidates(self, stuck_after: timedelta, pending_after: timedelta) -> list[SweepCandidate]: ...

    async def existing(self, document_ids: list[UUID]) -> dict[UUID, tuple[int, str]]:
        """Var olanların (sürüm, durum) eşlemesi."""
        ...

    async def purge_idempotency(self, older_than: timedelta) -> int: ...

    async def purge_assistant_runs(self, older_than: timedelta) -> int: ...

    async def purge_conversations(self, older_than: timedelta) -> int: ...

    async def purge_pending_attachments(self, older_than: timedelta) -> int: ...

    async def purge_agent_checkpoints(self, older_than: timedelta) -> int:
        """Onay bekleyip karar verilmemiş çalıştırmaların durumu (ADR-044); döner: silinen thread sayısı."""
        ...

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Araç kataloğu (ADR-048): gömmesi olmayan araçlar (bağlantı, ad, metin)."""
        ...

    async def set_tool_embeddings(self, items: list[tuple[UUID, str, list[float]]]) -> None: ...

    async def purge_api_runs(self, older_than: timedelta) -> int:
        """Çalıştırma API'si kayıtları (ADR-046): saklama süresi dolanlar."""
        ...

    async def purge_sandbox_rows(self) -> int:
        """Süresi dolan ham ek kaydı boşaltılır, üretilen dosya kaydı silinir (ADR-042); nesneleri süpürücü siler."""
        ...


class TenantJobScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[DocumentJobs]: ...


class TenantDirectory(Protocol):
    async def tenant_ids(self) -> list[UUID]: ...


class Limits(Protocol):
    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]: ...


class ObjectStore(Protocol):
    async def read(self, key: str) -> bytes: ...

    async def document_objects(self, tenant_id: UUID) -> dict[UUID, tuple[UUID, list[str]]]:
        """Kiracının nesneleri: document_id → (collection_id, anahtarlar)."""
        ...

    async def delete(self, keys: list[str]) -> None: ...

    async def sandbox_expired(self, prefix: str, older_than: timedelta) -> list[str]:
        """Sandbox kovasında öneki taşıyan ve `older_than`'dan eski nesneler (ADR-042)."""
        ...

    async def delete_sandbox(self, keys: list[str]) -> None: ...


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]: ...


class LoadGauge(Protocol):
    async def queue_depth(self) -> int | None:
        """Model sunucusunun bekleyen istek sayısı; bilinmiyorsa None (yerelde Ollama)."""
        ...


class Queue(Protocol):
    async def enqueue(self, tenant_id: UUID, document_id: UUID, version: int) -> None: ...


class QuestionStore(Protocol):
    """Soru konuları (ADR-033): bir kurumun RLS bağlamında."""

    async def enabled(self) -> bool: ...

    async def purge(self, older_than: timedelta) -> int: ...

    async def unembedded(self, limit: int) -> list[tuple[UUID, str]]: ...

    async def set_embedding(self, question_id: UUID, vector: list[float]) -> None: ...

    async def assistants(self) -> list[str]: ...

    async def recent(self, slug: str, limit: int) -> list[dict]: ...

    async def neighbours(self, slug: str, question_id: UUID, max_distance: float, limit: int) -> list[UUID]: ...

    async def replace_topics(self, slug: str, topics: list[dict]) -> None: ...


class QuestionScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[QuestionStore]: ...


class ToolEmbedder(Protocol):
    async def embed_tools(self, texts: list[str], tenant_id: UUID) -> list[list[float]]: ...


class QuestionEmbedder(Protocol):
    async def embed_questions(self, texts: list[str], tenant_id: UUID) -> list[list[float]]: ...

"""ingest-worker'ın dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Subscription
from ingest_worker.domain.chunking import Chunk
from modules.conversations.contract import ThreadDeleted
from modules.inference.contract import EmbeddingUnavailable  # noqa: F401 — port sözleşmesinin parçası
from modules.platform.contract import TenantDirectory, TenantLimits  # noqa: F401 — platform sözleşmesi (HS)

# Konuşma saklaması API thread'ini silince olay (H20 adım 8c); tüketici harness (runs-worker). agent_service.ports
# THREAD_EVENT_SUBSCRIPTIONS ile aynı (servisler birbirini import etmez; eşitlik testte)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription(ThreadDeleted.NAME, "hisar-runs", "harness-events", "harness.on_thread_deleted"),
)


@dataclass(frozen=True)
class ClaimedDocument:
    id: UUID
    collection_id: UUID
    filename: str
    object_key: str
    version: int
    acl_groups: tuple[str, ...]
    attempts: int


class DocumentJobs(Protocol):
    """Tek kiracı bağlamında (RLS) doküman işleri."""

    async def claim(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        """pending → processing (deneme +1). Sürüm eskiyse, satır yoksa veya başkası aldıysa None."""
        ...

    async def claimed(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        """Bu sürüm processing'deyse onu döner (iş akışı sahiplendi); değilse None."""
        ...

    async def active_chunk_count(self, exclude_document: UUID) -> int: ...

    async def complete(self, doc: ClaimedDocument, chunks: list[Chunk], embeddings: list[list[float]],
                       page_count: int | None, embedding_model: str) -> bool:
        """Yeni sürümün parçaları eklenir, eski sürümlerinkiler silinir, durum ready — TEK işlemde.
        Bu arada doküman silindiyse veya sürüm değiştiyse False (iş sessizce biter)."""
        ...

    async def fail(self, document_id: UUID, version: int, code: str) -> None: ...

    async def existing(self, document_ids: list[UUID]) -> dict[UUID, tuple[int, str]]:
        """Var olanların (sürüm, durum) eşlemesi."""
        ...


class TenantJobScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[DocumentJobs]: ...


class ToolCatalog(Protocol):
    """Araç kataloğu (ADR-048), tek kiracı bağlamında."""

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Gömmesi olmayan araçlar (bağlantı, ad, metin)."""
        ...

    async def set_tool_embeddings(self, items: list[tuple[UUID, str, list[float]]]) -> None: ...


class ToolCatalogScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[ToolCatalog]: ...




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

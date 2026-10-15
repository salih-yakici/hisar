"""ingest-worker'ın dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Subscription
from modules.conversations.contract import ThreadDeleted
from modules.inference.contract import EmbeddingUnavailable  # noqa: F401 — port sözleşmesinin parçası
from modules.platform.contract import TenantDirectory, TenantLimits  # noqa: F401 — platform sözleşmesi (HS)

# Konuşma saklaması API thread'ini silince olay (H20 adım 8c); tüketici harness (runs-worker). agent_service.ports
# THREAD_EVENT_SUBSCRIPTIONS ile aynı (servisler birbirini import etmez; eşitlik testte)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription(ThreadDeleted.NAME, "hisar-runs", "harness-events", "harness.on_thread_deleted"),
)


class ToolCatalog(Protocol):
    """Araç kataloğu (ADR-048), tek kiracı bağlamında."""

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Gömmesi olmayan araçlar (bağlantı, ad, metin)."""
        ...

    async def set_tool_embeddings(self, items: list[tuple[UUID, str, list[float]]]) -> None: ...


class ToolCatalogScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[ToolCatalog]: ...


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

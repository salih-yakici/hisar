"""agent-service'in dış dünyaya bağımlılıkları. Servisler yalnızca bunları bilir."""
from collections.abc import AsyncIterator
from typing import Protocol
from uuid import UUID

from dataclasses import dataclass

from agent_service.domain.caller import CallerKey
from hisar_core.limits import Limit


class KeyVerifier(Protocol):
    async def verify(self, key: str) -> CallerKey:
        """Anahtarı doğrular; geçersizse AppError yükseltir."""
        ...


class ModelGateway(Protocol):
    """Model çağrısı. Her metot CallerKey ister: servis anahtarıyla çağrı yapmanın yolu yok."""

    async def complete(self, caller: CallerKey, body: dict) -> dict: ...

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        """Hata durumu akış BAŞLAMADAN yükselir."""
        ...


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        """Kiracının etkin kısıt değeri (kiracı değeri ?? platform varsayılanı)."""
        ...


class TenantGuard(Protocol):
    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        """(durum, litellm_team_id) ya da kiracı yoksa None."""
        ...


@dataclass(frozen=True)
class SearchHit:
    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class DocumentInfo:
    id: UUID
    collection_id: UUID
    filename: str
    page_count: int | None
    chunk_count: int


@dataclass(frozen=True)
class DocumentText:
    info: DocumentInfo
    sections: tuple[tuple[tuple[str, ...], int | None, str], ...]   # (heading_path, page_from, içerik)


class DocumentSearch(Protocol):
    """rag-service. Sorgu gömmesi çağıranın anahtarıyla (ADR-009)."""

    async def search(self, caller: CallerKey, collection_ids: tuple[UUID, ...], query: str,
                     top_k: int) -> list[SearchHit]: ...


class DocumentLibrary(Protocol):
    """Kiracının dokümanları — her çağrı kiracı + koleksiyon + grup süzgeçli (kural 1)."""

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]: ...

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]: ...

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        ...

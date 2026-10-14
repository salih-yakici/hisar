"""knowledge sözleşmesi (ANAYASA §2, B2; HS): koleksiyon, doküman, arama.

Olaylar FK yerine (HS adım 3, K2): tüketiciler kendi tablolarındaki bağı kendileri temizler (B1, B4).
Okuma sözleşmesi `Library`: harness'in koleksiyon ve dokümanları okuduğu tek yol (HS 4a); evaluation'ın soru
önerisi pasajları (H19).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID


@dataclass(frozen=True)
class CollectionDeleted:
    """Koleksiyon silindi (dokümanları ve parçalarıyla). Tüketiciler: studio (asistan bağı), conversations
    (koleksiyonla açılan konuşmalar ve geri bildirimleri)."""
    NAME: ClassVar[str] = "knowledge.collection_deleted"
    tenant_id: UUID
    collection_id: UUID

    @property
    def key(self) -> str:
        return str(self.collection_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.collection_id))


# --- Okuma sözleşmesi: harness'in doküman kütüphanesi (HS adım 4a) ----------------------------------------------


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


@dataclass(frozen=True)
class Passage:
    """Hazır bir dokümandan okunabilir bir parça (değerlendirme sorusu önerisi, H19)."""
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    content: str

class Library(Protocol):
    """Kiracının dokümanları — her çağrı kiracı + koleksiyon + grup süzgeçli (ANAYASA §7.1)."""

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]: ...

    async def collection_grants(self, tenant_id: UUID,
                                collection_ids: tuple[UUID, ...]) -> tuple[tuple[UUID, ...], tuple[str, ...]]:
        """Asistana bağlı koleksiyonlar API anahtarı için yetkidir (docs/03): kiracıda var olanlar ve
        erişim gruplarının birleşimi (parça ACL'i bu gruplarla geçer)."""
        ...

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]: ...

    async def collection_names(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> tuple[str, ...]:
        """"Bulamadım" cevabında aranan koleksiyonlar (yalnızca çağıranın zaten erişebildikleri)."""
        ...

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        ...

    async def sample_passages(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], min_chars: int,
                              limit: int) -> list[Passage]:
        """Rastgele pasajlar: hazır dokümanlar, etkin parçalar, en az `min_chars`; tablo satırı ve dipnot değil.
        Grup süzgeci yok — yalnızca owner/admin işlemi (değerlendirme sorusu önerisi) çağırır."""
        ...

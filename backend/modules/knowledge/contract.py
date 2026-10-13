"""knowledge sözleşmesi (ANAYASA §2, B2; HS): koleksiyon, doküman, arama.

Olaylar FK yerine (HS adım 3, K2): tüketiciler kendi tablolarındaki bağı kendileri temizler (B1, B4).
Okuma sözleşmeleri (harness) HS adım 4'te gelir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar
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

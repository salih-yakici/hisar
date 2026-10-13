"""studio sözleşmesi (ANAYASA §2, B2; HS): asistan tanımı, sürüm, yayın, skill.

Olaylar FK yerine (HS adım 3, K2). Harness'in okuduğu asistan kataloğu HS adım 4'te gelir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar
from uuid import UUID


@dataclass(frozen=True)
class AssistantDeleted:
    """Asistan silindi. Tüketici: conversations (asistanla açılan konuşmalar ve geri bildirimleri)."""
    NAME: ClassVar[str] = "studio.assistant_deleted"
    tenant_id: UUID
    assistant_id: UUID

    @property
    def key(self) -> str:
        return str(self.assistant_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.assistant_id))

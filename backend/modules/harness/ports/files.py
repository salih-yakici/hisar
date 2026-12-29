"""Sandbox dosyalarının deposu (ADR-042, CAK): ham ek, üretilen dosya, konuşmanın çalışma alanı arşivi."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class GeneratedFile:
    id: UUID
    name: str
    size: int
    content_type: str


class FileStore(Protocol):
    """Sandbox dosyaları (göç 0038): ham ek okunur (yalnızca kiracının öneki), üretilen dosya yazılır + kaydedilir."""

    async def read_attachment(self, tenant_id: UUID, key: str) -> bytes | None: ...

    async def save_generated(self, tenant_id: UUID, user: str, assistant_slug: str, name: str, data: bytes,
                             content_type: str, ttl_days: int, run_id: UUID | None = None) -> GeneratedFile: ...

    async def run_files(self, tenant_id: UUID, run_id: UUID) -> list[GeneratedFile]:
        """Koşunun teslim edilmiş, süresi dolmamış dosyaları (kurtarma, CY)."""
        ...

    async def read_generated(self, key: str) -> bytes | None: ...

    async def read_workspace(self, tenant_id: UUID, conversation_id: UUID) -> bytes | None:
        """Konuşmanın çalışma alanı arşivi (CAK): yoksa None, okunamazsa `storage_unavailable`; ikisi karışmaz."""
        ...

    async def save_workspace(self, tenant_id: UUID, conversation_id: UUID, data: bytes) -> None:
        """Yazılamazsa `storage_unavailable`; önceki kayıt kalır."""
        ...

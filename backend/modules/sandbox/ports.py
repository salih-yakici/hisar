"""sandbox modülünün dış bağımlılıkları (ANAYASA §4)."""
from __future__ import annotations

from typing import Protocol
from uuid import UUID

from modules.sandbox.contract import SandboxDomain


class DomainStore(Protocol):
    """İzin listesi tablosu (göç 0046); ekleme ve silme denetim kaydıyla aynı transaction'da."""

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]: ...

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str) -> SandboxDomain: ...

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> str | None:
        """Silinen alan adı; yoksa None."""
        ...

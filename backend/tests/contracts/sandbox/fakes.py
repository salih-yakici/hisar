"""sandbox sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

from uuid import UUID


class FakeSandboxPolicy:
    """`SandboxPolicy`: kurumun izin listesi, kararlı sırayla; kayıt yoksa boş."""

    def __init__(self) -> None:
        self.domains: dict[UUID, set[str]] = {}

    async def list(self, tenant_id: UUID) -> tuple[str, ...]:
        return tuple(sorted(self.domains.get(tenant_id, ())))

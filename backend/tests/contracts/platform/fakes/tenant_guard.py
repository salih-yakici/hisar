"""platform sözleşme sahtesi: `FakeTenantGuard` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from uuid import UUID


class FakeTenantGuard:
    """`TenantGuard`: kurum → (durum, LiteLLM takımı)."""

    def __init__(self, bindings: dict | None = None) -> None:
        self.bindings: dict[UUID, tuple[str, str | None]] = bindings or {}

    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        return self.bindings.get(tenant_id)

    async def tenant_of_team(self, team_id: str) -> UUID | None:
        return next((t for t, (_, team) in self.bindings.items() if team == team_id), None)

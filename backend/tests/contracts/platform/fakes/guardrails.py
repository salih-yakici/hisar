"""platform sözleşme sahtesi: `FakeGuardrails` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeGuardrails:
    """GuardrailRepository: kiracı başına tek satır (RLS gibi süzülü)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self):
        return self._w.guardrails.get(self._t)

    async def save(self, settings, pack_version, updated_by):
        applied = now()
        self._w.guardrails[self._t] = (settings, applied)
        return applied

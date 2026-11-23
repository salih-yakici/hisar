"""studio sözleşme sahtesi: `FakeCatalogTemplates` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeCatalogTemplates:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def published(self):
        return [(d, v, at) for d, v, at, audience in self._w.catalog_templates if audience is None or self._t in audience]

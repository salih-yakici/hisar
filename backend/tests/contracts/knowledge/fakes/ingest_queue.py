"""knowledge sözleşme sahtesi: `FakeIngestQueue` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from tests.contracts.core.fakes import queued

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeIngestQueue:
    """İndeksleme işleri (`world.jobs` üzerinde görünüm) ve sıradaki yerleri."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID, int]]:
        return queued(self._w, "knowledge.ingest", UUID, UUID, int)

    async def positions(self, jobs):
        order = [(d, v) for _, d, v in self.jobs]
        return {j: order.index(j) + 1 for j in jobs if j in order}

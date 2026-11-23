"""evaluation sözleşme sahtesi: `FakeEvalQueue` (paket: `tests/contracts/evaluation/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from modules.evaluation.contract import EVAL_WORKFLOW
from tests.contracts.core.fakes import queued

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeEvalQueue:
    """Değerlendirme işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return queued(self._w, EVAL_WORKFLOW, UUID, UUID)

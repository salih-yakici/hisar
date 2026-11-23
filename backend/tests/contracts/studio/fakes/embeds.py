"""studio sözleşme sahtesi: `FakeEmbeds` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeEmbeds:
    """EmbedRepository: bileşik FK gibi yalnızca kiracının asistanına yazar."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, assistant_id):
        from modules.studio.contract import EmbedSettings
        return self._w.embeds.get((self._t, assistant_id), EmbedSettings())

    async def save(self, assistant_id, settings):
        owner = self._w.assistants.get(assistant_id)
        assert owner and owner[0] == self._t, "bileşik FK: başka kiracının asistanı"
        self._w.embeds[(self._t, assistant_id)] = settings

"""studio sözleşme sahtesi: `FakeGeneralAssistant` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import now


class FakeGeneralAssistant:
    """Genel asistan ayarı (ADR-037): satır yoksa varsayılan."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "general_assistant"):
            world.general_assistant = {}

    async def get(self):
        from modules.studio.contract import GeneralAssistantSettings
        return self._w.general_assistant.get(self._t, GeneralAssistantSettings())

    async def save(self, enabled, instructions, actor):
        from modules.studio.contract import GeneralAssistantSettings
        self._w.general_assistant[self._t] = GeneralAssistantSettings(enabled, instructions, actor, now())

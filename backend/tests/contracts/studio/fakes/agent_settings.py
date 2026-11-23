"""studio sözleşme sahtesi: `FakeAgentSettings` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from tests.contracts.core.fakes import now


class FakeAgentSettings:
    """Kurum talimatı (göç 0034): satır yoksa boş."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "agent_settings"):
            world.agent_settings = {}

    async def get(self):
        from modules.studio.contract import AgentSettings
        return self._w.agent_settings.get(self._t, AgentSettings())

    async def save(self, instructions, actor):
        from modules.studio.contract import AgentSettings
        self._w.agent_settings[self._t] = AgentSettings(instructions, actor, now())

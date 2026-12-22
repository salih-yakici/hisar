"""studio sözleşme sahtesi: `FakeGeneralAssistant` (paket: `tests/contracts/studio/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace

from tests.contracts.core.fakes import now


class FakeGeneralAssistant:
    """Genel asistan ayarı (ADR-037): satır yoksa varsayılan; anahtarlardan ve düşünme seviyesinden (RE) yalnızca
    verilenler yazılır (ses de, GSS); genel sohbete bağlı koleksiyonlar kurum başına (GY)."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id
        if not hasattr(world, "general_assistant"):
            world.general_assistant = {}
        if not hasattr(world, "general_collections"):
            world.general_collections = {}

    async def get(self):
        from modules.studio.contract import GeneralAssistantSettings
        return self._w.general_assistant.get(self._t, GeneralAssistantSettings())

    async def save(self, enabled, instructions, actor, switches=None, reasoning_effort=None, reasoning_set=False,
                   voice=None, voice_set=False):
        from modules.studio.contract import GeneralSwitch
        current = await self.get()
        chosen = {GeneralSwitch(k).value: bool(v) for k, v in (switches or {}).items()}
        if reasoning_set:                                   # yalnızca verildiyse (RE)
            chosen["reasoning_effort"] = reasoning_effort
        if voice_set:                                       # yalnızca verildiyse (GSS)
            chosen["voice"] = voice
        self._w.general_assistant[self._t] = replace(current, enabled=enabled, instructions=instructions,
                                                     changed_by=actor, changed_at=now(), **chosen)

    async def collection_ids(self):
        return tuple(sorted(self._w.general_collections.get(self._t, ())))

    async def set_collections(self, collection_ids):
        self._w.general_collections[self._t] = tuple(collection_ids)

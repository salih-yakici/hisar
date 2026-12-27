"""voice sözleşme sahtesi: `FakeVoiceAccess` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from modules.voice.domain.voices import PresetVoices, call_voice, clone_id, general_unfit

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeVoiceAccess:
    """`VoiceAccess` (YT3 K9; GSS): kurumun ses kütüphanesi `world.voice_store` (`FakeVoiceStore`), hazır ses bilgisi
    `world.voice_presets` (`PresetVoices`; Postgres tarafında bileşimin `partial(PgVoiceTables, presets=...)`
    bağlaması). Kütüphane yoksa kurum sesi yok; hazır ses bilgisi yoksa görüşme sesi soruları hata verir."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _voices(self):
        store = self._w.__dict__.get("voice_store")
        return store.voices.items() if store else ()

    async def groups(self):
        return {str(v["id"]): tuple(v["allowed_groups"]) for (t, _), v in self._voices()
                if t == self._t and v.get("allowed_groups") and v["status"] != "revoked"}

    async def call_voice(self, voice_id: str) -> str:
        return call_voice(self._presets(), voice_id)

    async def unfit_for_general(self, voice_id: str):
        presets, cid = self._presets(), clone_id(voice_id)
        found = next((v for (t, i), v in self._voices() if t == self._t and i == cid), None)
        return general_unfit(presets, voice_id,
                             None if found is None else (found["status"], tuple(found.get("allowed_groups", ()))))

    def _presets(self) -> PresetVoices:
        presets = self._w.__dict__.get("voice_presets")
        if presets is None:
            raise RuntimeError("hazır ses bilgisi bağlanmadı (world.voice_presets)")
        return presets

"""voice sözleşme sahtesi: `FakeVoiceAccess` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeVoiceAccess:
    """`VoiceAccess` (YT3 K9): kurumun ses kütüphanesindeki (`world.voice_store`, `FakeVoiceStore`) gruba kısıtlı ve
    geri çekilmemiş sesler: kimlik (metin) → gruplar. Kütüphane yoksa boş."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def groups(self):
        store = self._w.__dict__.get("voice_store")
        voices = store.voices.items() if store else ()
        return {str(v["id"]): tuple(v["allowed_groups"]) for (t, _), v in voices
                if t == self._t and v.get("allowed_groups") and v["status"] != "revoked"}

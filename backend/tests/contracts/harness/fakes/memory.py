"""harness sözleşme sahtesi: `FakeMemory` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from modules.harness.ports import PREF_REASONING, MemoryPreferences

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeMemory:
    """Kullanıcı ve asistan belleği (AM5): kapsam (önek) → anahtar → not."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._notes = world.__dict__.setdefault("memory_notes", {})
        self._off = world.__dict__.setdefault("memory_off", {})

    async def notes(self, prefix, limit):
        return [(k, v, datetime.now(UTC)) for k, v in self._notes.get(prefix, {}).items()][:limit]

    async def notes_under(self, root, limit):
        return [(p.removeprefix(f"{root}."), k, v, datetime.now(UTC), "Asistan") for p, notes in self._notes.items()
                if p.startswith(f"{root}.") for k, v in notes.items()][:limit]

    async def forget_under(self, root):
        removed = 0
        for p, notes in self._notes.items():
            if p.startswith(f"{root}."):
                removed += len(notes)
                notes.clear()
        return removed

    async def edit(self, prefix, key, note):
        if key not in self._notes.get(prefix, {}):
            return 0
        self._notes[prefix][key] = note
        return 1

    async def forget(self, prefix, key=None):
        notes = self._notes.get(prefix, {})
        if key is None:
            count = len(notes)
            notes.clear()
            return count
        return 1 if notes.pop(key, None) is not None else 0

    async def preferences(self, prefix, key):
        return MemoryPreferences(**{k: v for k, v in self._off.get(prefix, {}).items() if k != PREF_REASONING})

    async def save_preferences(self, prefix, key, changes):
        self._off[prefix] = {**self._off.get(prefix, {}), **changes}

    async def reasoning_preference(self, prefix, key):
        return self._off.get(prefix, {}).get(PREF_REASONING)

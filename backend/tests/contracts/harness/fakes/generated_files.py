"""harness sözleşme sahtesi: `FakeGeneratedFiles` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations


class FakeGeneratedFiles:
    """Üretilen dosyalar (ADR-042): kiracıya süzülü."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    async def get(self, file_id):
        entry = self._w.__dict__.setdefault("generated_files", {}).get(file_id)
        return entry[1] if entry and entry[0] == self._t else None

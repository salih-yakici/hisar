"""platform sözleşme sahtesi: `FakeTxt` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations


class FakeTxt:
    def __init__(self) -> None:
        self.records: dict[str, list[str]] = {}

    async def txt(self, name):
        return self.records.get(name, [])

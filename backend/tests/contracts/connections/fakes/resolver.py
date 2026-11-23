"""connections sözleşme sahtesi: `FakeResolver` (paket: `tests/contracts/connections/fakes/__init__.py`)."""
from __future__ import annotations


class FakeResolver:
    def __init__(self) -> None:
        self.answers: dict[str, list[str]] = {}

    async def resolve(self, host):
        return self.answers.get(host, ["93.184.216.34"])

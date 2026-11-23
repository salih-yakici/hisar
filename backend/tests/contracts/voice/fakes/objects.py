"""voice sözleşme sahtesi: `FakeObjects` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations


class FakeObjects:
    def __init__(self):
        self.data: dict = {}

    async def put(self, key, data, content_type):
        self.data[key] = data

    async def get(self, key):
        return self.data.get(key)

    async def delete(self, keys):
        for k in keys:
            self.data.pop(k, None)

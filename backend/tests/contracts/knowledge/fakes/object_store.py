"""knowledge sözleşme sahtesi: `FakeObjectStore` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError


class FakeObjectStore:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail = False

    async def put(self, key, file, size, content_type):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        file.seek(0)
        self.objects[key] = file.read()

    async def delete_prefix(self, prefix):
        if self.fail:
            raise AppError("storage_unavailable", 502, "x")
        keys = [k for k in self.objects if k.startswith(prefix)]
        for k in keys:
            del self.objects[k]
        return len(keys)

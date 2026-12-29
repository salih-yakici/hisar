"""sandbox sözleşme sahtesi: `FakeSandboxFiles` (paket: `tests/contracts/sandbox/fakes/__init__.py`)."""
from __future__ import annotations

from hisar_core.errors import AppError
from modules.sandbox.contract import workspace_key


class FakeSandboxFiles:
    """`SandboxFiles` (gerçeği `S3SandboxFiles`, tek kova): ham ek ve üretilen dosya aynı anahtar uzayında; olmayan
    anahtar okununca None, silinince sessiz. `raw` ve `generated` aynı sözlüğün iki adı (testler okunaklı yazsın).
    `down`: depo erişilemez — yazma / okuma `storage_unavailable` (502), silme yine sessiz."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.raw = self.generated = self.objects
        self.deleted: list[str] = []
        self.down = False

    def _check(self) -> None:
        if self.down:
            raise AppError("storage_unavailable", 502, "Depolama hatası: sahte")

    async def put_raw(self, key, data, content_type):
        self._check()
        self.objects[key] = data

    async def delete_raw(self, key):
        if self.down:
            return
        self.deleted.append(key)
        self.objects.pop(key, None)

    async def read_generated(self, key):
        self._check()
        return self.objects.get(key)

    async def delete_workspaces(self, tenant_id, conversation_ids):
        if conversation_ids:
            self._check()
        for conversation_id in conversation_ids:
            self.objects.pop(workspace_key(tenant_id, conversation_id), None)

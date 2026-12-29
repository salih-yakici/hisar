"""Sandbox dosyaları (ADR-042; sözleşme `SandboxFiles`): bağlayan süreç (portal-api) portal-files kullanıcısını
verir — ham eki yazar / siler, üretilen dosyayı okur, silinen konuşmanın arşivini siler. Başka kova ya da
önek yetkisi yok (infra/objectstore/sandbox-portal-policy.json)."""
from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, StorageError
from modules.sandbox.contract import workspace_key


def _unavailable(exc: StorageError) -> AppError:
    return AppError("storage_unavailable", 502, f"Depolama hatası: {exc.code}")


class S3SandboxFiles:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def put_raw(self, key: str, data: bytes, content_type: str) -> None:
        try:
            await self._b.put(key, data, content_type)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def delete_raw(self, key: str) -> None:
        """Silinemezse süpürücü süre dolunca yine siler; hata depo sınırında loglandı."""
        try:
            await self._b.delete([key])
        except StorageError:
            return

    async def read_generated(self, key: str) -> bytes | None:
        try:
            return await self._b.get(key)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def delete_workspaces(self, tenant_id: UUID, conversation_ids: Sequence[UUID]) -> None:
        if not conversation_ids:
            return
        try:
            await self._b.delete([workspace_key(tenant_id, c) for c in conversation_ids])
        except StorageError as exc:
            raise _unavailable(exc) from exc

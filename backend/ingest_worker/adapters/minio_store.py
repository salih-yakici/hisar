"""ObjectStore'un MinIO uygulaması (ingest kullanıcısı: doküman kovasını okur/siler)."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from minio import Minio
from minio.deleteobjects import DeleteObject

from hisar_core.documents.keys import tenant_prefix


class MinioObjectStore:
    def __init__(self, client: Minio, bucket: str, sandbox_bucket: str = "sandbox") -> None:
        self._c, self._bucket, self._sandbox = client, bucket, sandbox_bucket

    async def read(self, key: str) -> bytes:
        def _read() -> bytes:
            response = self._c.get_object(self._bucket, key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()
        return await asyncio.to_thread(_read)

    async def document_objects(self, tenant_id: UUID) -> dict[UUID, tuple[UUID, list[str]]]:
        prefix = tenant_prefix(tenant_id)

        def _list() -> dict[UUID, tuple[UUID, list[str]]]:
            found: dict[UUID, tuple[UUID, list[str]]] = {}
            for obj in self._c.list_objects(self._bucket, prefix, recursive=True):
                parts = obj.object_name.split("/")        # t/<t>/c/<c>/d/<d>/v<n>
                if len(parts) != 7 or parts[4] != "d":
                    continue
                try:
                    collection_id, document_id = UUID(parts[3]), UUID(parts[5])
                except ValueError:
                    continue
                found.setdefault(document_id, (collection_id, []))[1].append(obj.object_name)
            return found
        return await asyncio.to_thread(_list)

    async def sandbox_expired(self, prefix: str, older_than: timedelta) -> list[str]:
        cutoff = datetime.now(UTC) - older_than

        def _list() -> list[str]:
            return [o.object_name for o in self._c.list_objects(self._sandbox, prefix, recursive=True)
                    if o.last_modified is not None and o.last_modified < cutoff]
        return await asyncio.to_thread(_list)

    async def delete_sandbox(self, keys: list[str]) -> None:
        if not keys:
            return

        def _delete() -> None:
            errors = list(self._c.remove_objects(self._sandbox, [DeleteObject(k) for k in keys]))
            if errors:
                raise OSError(f"MinIO silme hatası: {errors[0].code}")
        await asyncio.to_thread(_delete)

    async def delete(self, keys: list[str]) -> None:
        def _delete() -> None:
            errors = list(self._c.remove_objects(self._bucket, [DeleteObject(k) for k in keys]))
            if errors:
                raise OSError(f"MinIO silme hatası: {errors[0].code}")
        await asyncio.to_thread(_delete)

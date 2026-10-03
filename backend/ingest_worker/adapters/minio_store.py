"""ObjectStore'un MinIO uygulaması (ingest kullanıcısı: doküman kovasını okur/siler)."""
from __future__ import annotations

import asyncio
from uuid import UUID

from minio import Minio
from minio.deleteobjects import DeleteObject

from hisar_core.documents.keys import tenant_prefix


class MinioObjectStore:
    def __init__(self, client: Minio, bucket: str) -> None:
        self._c, self._bucket = client, bucket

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

    async def delete(self, keys: list[str]) -> None:
        def _delete() -> None:
            errors = list(self._c.remove_objects(self._bucket, [DeleteObject(k) for k in keys]))
            if errors:
                raise OSError(f"MinIO silme hatası: {errors[0].code}")
        await asyncio.to_thread(_delete)

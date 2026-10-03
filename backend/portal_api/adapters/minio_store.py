"""ObjectStore'un MinIO uygulaması. Resmi istemci senkron: iş parçacığı havuzunda çalışır."""
from __future__ import annotations

from typing import BinaryIO

from minio import Minio
from minio.deleteobjects import DeleteObject
from minio.error import S3Error
from starlette.concurrency import run_in_threadpool
from urllib3.exceptions import HTTPError

from hisar_core.errors import AppError


def _unavailable(exc: Exception) -> AppError:
    return AppError("storage_unavailable", 502, f"Depolama hatası: {type(exc).__name__}")


class MinioObjectStore:
    """Bu kullanıcı yalnızca doküman kovasına yazar/siler (infra/minio, security Z7 kalıbı)."""

    def __init__(self, client: Minio, bucket: str) -> None:
        self._c, self._bucket = client, bucket

    async def put(self, key: str, file: BinaryIO, size: int, content_type: str) -> None:
        file.seek(0)
        try:
            await run_in_threadpool(self._c.put_object, self._bucket, key, file, size, content_type=content_type)
        except (S3Error, HTTPError, OSError) as exc:
            raise _unavailable(exc) from None

    async def delete_prefix(self, prefix: str) -> int:
        def _delete() -> int:
            objects = [DeleteObject(o.object_name) for o in self._c.list_objects(self._bucket, prefix, recursive=True)]
            errors = list(self._c.remove_objects(self._bucket, objects)) if objects else []
            if errors:
                raise S3Error(errors[0].code, errors[0].message, prefix, None, None, None)
            return len(objects)

        try:
            return await run_in_threadpool(_delete)
        except (S3Error, HTTPError, OSError) as exc:
            raise _unavailable(exc) from None

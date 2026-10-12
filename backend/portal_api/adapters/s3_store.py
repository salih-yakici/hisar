"""ObjectStore'un S3 uygulaması (RustFS, ADR-028). portal-docs kullanıcısı yalnızca doküman kovasına yazar/siler
(infra/objectstore, security Z7 kalıbı). Hata `hisar_core.objectstore` sınırında loglanır."""
from __future__ import annotations

from typing import BinaryIO

from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, StorageError


def _unavailable(exc: StorageError) -> AppError:
    return AppError("storage_unavailable", 502, f"Depolama hatası: {exc.code}")


class S3ObjectStore:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def put(self, key: str, file: BinaryIO, size: int, content_type: str) -> None:
        try:
            await self._b.put(key, file, content_type, size)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def delete_prefix(self, prefix: str) -> int:
        try:
            return await self._b.delete_prefix(prefix)
        except StorageError as exc:
            raise _unavailable(exc) from exc

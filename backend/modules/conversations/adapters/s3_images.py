"""Sohbet resmi deposu (GR, K8; sözleşme `ImageStore`, `ImageReader`): `conversations` kovası, `images/` öneki.
Bağlayan süreç kendi depo kullanıcısını verir (infra/objectstore/conversations-*-policy.json): portal-api
`portal-images` (yaz / sil / önekli listele, okuma yok), agent-service ve runs-worker `agent-images` (yalnızca oku),
ingest-worker süpürme kullanıcısı (listele / sil)."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.objectstore import S3Bucket, StorageError
from modules.conversations.contract import IMAGES_PREFIX, StoredImage, owned_by

CONTENT_TYPE = "image/webp"            # temizleme her resmi meta verisiz WebP'ye yeniden kodlar


def _unavailable(exc: StorageError) -> AppError:
    return AppError("storage_unavailable", 502, f"Depolama hatası: {exc.code}")


def _check_prefix(prefix: str) -> None:
    if not prefix.startswith(IMAGES_PREFIX) or not prefix.endswith("/") or ".." in prefix:
        raise ValueError("resim öneki images/ altında ve / ile biter")


class S3ImageStore:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def put(self, key: str, data: bytes) -> None:
        try:
            await self._b.put(key, data, CONTENT_TYPE)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def delete(self, keys: list[str]) -> None:
        if not keys:
            return
        try:
            await self._b.delete(keys)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def delete_prefix(self, prefix: str) -> int:
        _check_prefix(prefix)
        try:
            return await self._b.delete_prefix(prefix)
        except StorageError as exc:
            raise _unavailable(exc) from exc

    async def objects(self, prefix: str) -> list[StoredImage]:
        _check_prefix(prefix)
        try:
            return [StoredImage(o.key, o.last_modified) async for o in self._b.list(prefix)]
        except StorageError as exc:
            raise _unavailable(exc) from exc


class S3ImageReader:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def read(self, tenant_id: UUID, key: str) -> bytes | None:
        if not owned_by(tenant_id, key):              # başka kurumun ya da biçimsiz anahtar: depoya sorulmaz
            return None
        try:
            return await self._b.get(key)
        except StorageError as exc:
            raise _unavailable(exc) from exc

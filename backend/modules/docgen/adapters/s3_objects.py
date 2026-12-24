"""docgen nesneleri (SM): RustFS, nesne deposu kullanıcısı `docgen` (politika yalnızca `docgen/` öneki; adım 8).
Anahtar `docgen/<kurum>/<kimlik>`'i servis kurar (`ports.object_key`); burada yalnızca önek denetimi."""
from __future__ import annotations

from hisar_core.objectstore import S3Bucket
from modules.docgen.ports import OBJECT_PREFIX


def _checked(key: str) -> str:
    if not key.startswith(OBJECT_PREFIX + "/") or ".." in key:
        raise ValueError("docgen öneki dışında nesne anahtarı")
    return key


class S3TemplateObjects:
    def __init__(self, bucket: S3Bucket) -> None:
        self._b = bucket

    async def aclose(self) -> None:
        await self._b.aclose()

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await self._b.put(_checked(key), data, content_type)

    async def get(self, key: str) -> bytes | None:
        return await self._b.get(_checked(key))

    async def delete(self, key: str) -> None:
        await self._b.delete([_checked(key)])

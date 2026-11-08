"""`AudioObjects`'in nesne deposu uygulaması (SES S4a): `voice` kovası, kurumun ses kayıtları (klon örneği, rıza
kaydı). Anahtar `<kurum>/…` ile başlar; servis kullanıcısı yalnızca bu kovaya yetkili (infra/objectstore)."""
from __future__ import annotations

from hisar_core.objectstore import S3Bucket


class S3AudioObjects:
    def __init__(self, bucket: S3Bucket) -> None:
        self._bucket = bucket

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await self._bucket.put(key, data, content_type)

    async def get(self, key: str) -> bytes | None:
        return await self._bucket.get(key)

    async def delete(self, keys: list[str]) -> None:
        if keys:
            await self._bucket.delete(keys)

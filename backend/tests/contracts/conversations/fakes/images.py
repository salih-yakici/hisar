"""conversations sözleşme sahtesi: `FakeImageStore` (sohbet resmi deposu, GR) — bellek içi kova; `ImageStore` ve
`ImageReader` anlamıyla aynı (okuyucu kurumun biçimli anahtarı dışında depoya sormaz)."""
from __future__ import annotations

from datetime import UTC, datetime

from hisar_core.errors import AppError
from modules.conversations.contract import IMAGES_PREFIX, StoredImage, owned_by


class FakeImageStore:
    def __init__(self) -> None:
        self.objects_by_key: dict[str, tuple[bytes, datetime]] = {}
        self.asked: list[str] = []                    # okuyucunun depoya sorduğu anahtarlar
        self.fail = False                             # True → depo ulaşılamaz (storage_unavailable)

    def _check(self) -> None:
        if self.fail:
            raise AppError("storage_unavailable", 502, "Depolama hatası: deneme")

    async def put(self, key, data):
        self._check()
        self.objects_by_key[key] = (data, datetime.now(UTC))

    async def delete(self, keys):
        self._check()
        for k in keys:
            self.objects_by_key.pop(k, None)

    async def delete_prefix(self, prefix):
        assert prefix.startswith(IMAGES_PREFIX) and prefix.endswith("/") and ".." not in prefix
        self._check()
        doomed = [k for k in self.objects_by_key if k.startswith(prefix)]
        await self.delete(doomed)
        return len(doomed)

    async def objects(self, prefix):
        self._check()
        return [StoredImage(k, at) for k, (_, at) in self.objects_by_key.items() if k.startswith(prefix)]

    async def read(self, tenant_id, key):
        if not owned_by(tenant_id, key):
            return None
        self._check()
        self.asked.append(key)
        found = self.objects_by_key.get(key)
        return found[0] if found else None

    def age(self, key, at: datetime) -> None:
        """Nesnenin son değişme zamanını geri al (süpürücü testi)."""
        self.objects_by_key[key] = (self.objects_by_key[key][0], at)

"""Sohbet resmi süpürmesi (GR, K6, K8, K9): ingest-worker'ın zamanlanmış işi (kablolama adım 8), süpürme
kullanıcısıyla (`conversations` kovasında listele / sil). Olaylı silmenin emniyet ağıdır; hiçbir resim konuşma
saklama süresi + 1 günden uzun kalmaz.

Kurum kurum, her biri kendi RLS bağlamında:
- `conversation_retention_days` + 1 günden eski nesne (90 günden uzun süren konuşmada eski resmin yerine adı kalır);
- satırı olmayan ve 1 günden eski (yetim) nesne: silme yolunda nesnesi silinemeyen ya da satırı yazılamayan yükleme.

Kurum dizininde olmayan kurumun öneki toptan silinir (K9; elle kurum silmede de çalışır). Arızada güvenli (security
koşul 6): dizin okunamaz ya da boşsa toptan silme yapılmaz (log + `hisar_image_sweep_skipped_total`); önek UUID
değilse dokunulmaz; dizinde olan (askıdaki dahil) kurumun öneki kalır; kurum kaydı durumundan bağımsız hâlâ varsa
kalır; öneğin en yeni nesnesi 1 günden gençse kalır.
"""
from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.metrics import observe_image_sweep_skipped
from modules.conversations.contract import IMAGES_PREFIX, ImageStore, StoredImage, tenant_images_prefix, tenant_of
from modules.conversations.ports import RetentionScope, TenantPresence
from modules.platform.contract import TenantDirectory, TenantLimits

log = logging.getLogger("hisar.conversations")
GRACE = timedelta(days=1)


class ImageSweep:
    def __init__(self, directory: TenantDirectory, presence: TenantPresence, store: ImageStore,
                 scope: RetentionScope, limits: TenantLimits,
                 clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._dir, self._presence, self._store = directory, presence, store
        self._scope, self._limits, self._clock = scope, limits, clock

    async def run(self) -> int:
        now = self._clock()
        by_tenant: dict[UUID, list[StoredImage]] = defaultdict(list)
        try:
            listed = await self._store.objects(IMAGES_PREFIX)
        except AppError:
            log.warning("conversations.image_sweep_failed", extra={"reason": "store"}, exc_info=True)
            return 0
        for image in listed:
            if (tenant_id := tenant_of(image.key)) is not None:      # UUID olmayan öneke dokunulmaz
                by_tenant[tenant_id].append(image)
        try:
            known = await self._dir.tenant_ids()
        except Exception:
            log.warning("conversations.image_sweep_skipped", extra={"reason": "unreadable"}, exc_info=True)
            observe_image_sweep_skipped("unreadable")
            return 0
        if not known:
            log.warning("conversations.image_sweep_skipped", extra={"reason": "empty"})
            observe_image_sweep_skipped("empty")
            return 0
        deleted = 0
        for tenant_id, images in by_tenant.items():
            try:
                if tenant_id in known:
                    deleted += await self._sweep_tenant(tenant_id, images, now)
                else:
                    deleted += await self._sweep_gone(tenant_id, images, now)
            except Exception:
                log.warning("conversations.image_sweep_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if deleted:
            log.info("conversations.images_swept", extra={"objects": deleted})
        return deleted

    async def _sweep_tenant(self, tenant_id: UUID, images: list[StoredImage], now: datetime) -> int:
        keep = timedelta(days=(await self._limits.effective(tenant_id))[Limit.CONVERSATION_RETENTION_DAYS]) + GRACE
        async with self._scope(tenant_id) as store:
            rows = await store.image_keys()
        doomed = [i.key for i in images
                  if i.last_modified < now - keep or (i.key not in rows and i.last_modified < now - GRACE)]
        await self._store.delete(doomed)
        return len(doomed)

    async def _sweep_gone(self, tenant_id: UUID, images: list[StoredImage], now: datetime) -> int:
        """Dizinde olmayan kurum (K9): kaydı durumundan bağımsız yoksa ve önekte 1 günden genç nesne yoksa."""
        if max(i.last_modified for i in images) >= now - GRACE:
            return 0
        if await self._presence.exists(tenant_id):
            log.info("conversations.image_sweep_kept", extra={"tenant_id": str(tenant_id)})
            return 0
        return await self._store.delete_prefix(tenant_images_prefix(tenant_id))

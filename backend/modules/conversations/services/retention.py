"""Konuşma ve sohbet eki saklama (ADR-032, ADR-038, ADR-042), conversations modülünün tabloları.

Zamanlanmış iş (ingest-worker bağlar), kiracı kiracı ve her biri kendi RLS bağlamında:
- son iletisi kurumun `conversation_retention_days` süresinden eski konuşmalar (iletiler CASCADE); Agent Protocol
  thread'i silinince `conversations.thread_deleted` aynı transaction'da (harness izini temizler, H20 adım 8c);
- konuşmaya hiç bağlanmamış, 24 saati geçmiş ekler;
- süresi dolan ham ekin kaydı boşaltılır (nesneyi sandbox süpürmesi siler);
- silinen satırların sohbet resimleri (GR) işlem sonrası depodan silinir; silinemezse resim süpürücüsü
  (`services/image_sweep.py`) yetim olarak toplar.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from hisar_core.limits import Limit
from modules.conversations.contract import ImageStore
from modules.conversations.ports import RetentionScope
from modules.conversations.services.image_upload import release_images
from modules.platform.contract import TenantDirectory, TenantLimits

log = logging.getLogger("hisar.conversations")
PENDING_ATTACHMENT_TTL = timedelta(hours=24)


class ConversationRetention:
    def __init__(self, directory: TenantDirectory, scope: RetentionScope, limits: TenantLimits,
                 images: ImageStore | None = None) -> None:
        """`images`: sohbet resmi deposu (süpürme kullanıcısı); yoksa nesneleri yalnızca süpürücü toplar."""
        self._dir, self._scope, self._limits, self._images = directory, scope, limits, images

    async def run(self) -> int:
        purged = 0
        for tenant_id in await self._dir.tenant_ids():
            try:
                keep = timedelta(days=(await self._limits.effective(tenant_id))[Limit.CONVERSATION_RETENTION_DAYS])
                async with self._scope(tenant_id) as store:
                    purged += await store.purge_conversations(keep)
                    purged += await store.purge_pending_attachments(PENDING_ATTACHMENT_TTL)
                    purged += await store.clear_expired_raw()
                await release_images(self._images, store.released_images())
            except Exception:
                log.warning("conversations.retention_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        if purged:
            log.info("conversations.retention", extra={"purged": purged})
        return purged

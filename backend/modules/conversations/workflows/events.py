"""conversations'ın olay tüketicileri (HS adım 3, K2/K3): asistan ya da koleksiyon silinince onunla açılan
konuşmalar (iletiler ve ekler kendi tablolarında birlikte) ve geri bildirimler silinir — bugünkü davranış. Kişi
kurumdan çıkarılınca (`platform.user_removed`) satırlar `users` CASCADE ile gider; kişinin resim öneki burada silinir
(GR, K8).

FK yerine olay (B1, B4): bu tablolar conversations'ın, temizliği conversations yapar. Satır silme tek DBOS
transaction'ı; silinen konuşmaların resim anahtarları (kimlik, içerik değil) aynı ifadede toplanıp transaction'ın
sonucuyla döner, nesneler ardından silinir (olmayanı silmek başarı: kurtarmada yeniden koşması zararsız; depo yanıt
vermezse loglanır, süpürücü yetim olarak toplar). Kişi öneki adımda, üstel geri çekilmeyle. İki kez gelse de sonuç
aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded
from sqlalchemy import text

from hisar_core.durable import INSTANCE_NAME, RETRY_OUTBOX, datasource
from hisar_core.errors import AppError
from modules.conversations.contract import (
    EVENTS_CLASS,
    ON_ASSISTANT_DELETED,
    ON_COLLECTION_DELETED,
    ON_USER_REMOVED,
    ImageStore,
    person_images_prefix,
)
from modules.conversations.services.image_upload import release_images

log = logging.getLogger("hisar.conversations")

# Konuşmalar silinir; eklerin resim anahtarları aynı ifadenin anlık görüntüsünden (CASCADE ifade sonunda)
_PURGE = """
    WITH gone AS (DELETE FROM conversations WHERE tenant_id = :t AND {column} = :id RETURNING id)
    SELECT g.id, a.image_key FROM gone g
      LEFT JOIN conversation_attachments a
        ON a.tenant_id = :t AND a.conversation_id = g.id AND a.image_key IS NOT NULL"""


async def _purge(column: str, tenant_id: str, ref: str) -> list[Any]:
    """→ [silinen konuşma sayısı, resim anahtarları]."""
    s, params = datasource.session(), {"t": UUID(tenant_id), "id": UUID(ref)}
    await s.execute(text(f"DELETE FROM message_feedback WHERE tenant_id = :t AND {column} = :id"), params)
    rows = (await s.execute(text(_PURGE.format(column=column)), params)).all()
    return [len({r.id for r in rows}), [r.image_key for r in rows if r.image_key]]


@datasource.transaction
async def _purge_assistant(tenant_id: str, assistant_id: str) -> list[Any]:
    return await _purge("assistant_id", tenant_id, assistant_id)


@datasource.transaction
async def _purge_collection(tenant_id: str, collection_id: str) -> list[Any]:
    return await _purge("collection_id", tenant_id, collection_id)


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class ConversationEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur. `images`: sohbet resmi deposu (portal-images
    kullanıcısı); sır tanımsız kurulumda None (resim de saklanmamıştır)."""

    def __init__(self, images: ImageStore | None = None) -> None:
        self._images = images
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_forget_person_images", **RETRY_OUTBOX, should_retry=lambda exc: isinstance(exc, AppError))
    async def _forget_person_images(self, tenant_id: str, subject: str) -> int:
        if self._images is None:
            return 0
        return await self._images.delete_prefix(person_images_prefix(UUID(tenant_id), subject))

    async def _released(self, purged: list[Any]) -> int:
        count, keys = purged
        await release_images(self._images, keys)
        return count

    @DBOS.workflow(name=ON_ASSISTANT_DELETED)
    async def on_assistant_deleted(self, tenant_id: str, assistant_id: str) -> int:
        return await self._released(await _purge_assistant(tenant_id, assistant_id))

    @DBOS.workflow(name=ON_COLLECTION_DELETED)
    async def on_collection_deleted(self, tenant_id: str, collection_id: str) -> int:
        return await self._released(await _purge_collection(tenant_id, collection_id))

    @DBOS.workflow(name=ON_USER_REMOVED)
    async def on_user_removed(self, tenant_id: str, subject: str) -> int:
        """Satırlar `users` CASCADE ile gitti; kişinin önekindeki nesneler (yalnızca bu kurumda, bu kişinin)."""
        if not subject:
            return 0
        try:
            return await self._forget_person_images(tenant_id, subject)
        except DBOSMaxStepRetriesExceeded:
            log.warning("conversations.person_images_gave_up", extra={"tenant_id": tenant_id})
            return -1

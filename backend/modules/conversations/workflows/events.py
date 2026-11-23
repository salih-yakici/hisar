"""conversations'ın olay tüketicileri (HS adım 3, K2/K3): asistan ya da koleksiyon silinince onunla açılan
konuşmalar (iletiler ve ekler kendi tablolarında birlikte) ve geri bildirimler silinir — bugünkü davranış.

FK yerine olay (B1, B4): bu tablolar conversations'ın, temizliği conversations yapar. Tek DBOS transaction'ı; iki kez
gelse de sonuç aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy import text

from hisar_core.durable import INSTANCE_NAME, datasource
from modules.conversations.contract import EVENTS_CLASS, ON_ASSISTANT_DELETED, ON_COLLECTION_DELETED


@datasource.transaction
async def _purge_assistant(tenant_id: str, assistant_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "id": UUID(assistant_id)}
    await s.execute(text("DELETE FROM message_feedback WHERE tenant_id = :t AND assistant_id = :id"), params)
    result = await s.execute(text("DELETE FROM conversations WHERE tenant_id = :t AND assistant_id = :id"), params)
    return result.rowcount or 0


@datasource.transaction
async def _purge_collection(tenant_id: str, collection_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "id": UUID(collection_id)}
    await s.execute(text("DELETE FROM message_feedback WHERE tenant_id = :t AND collection_id = :id"), params)
    result = await s.execute(text("DELETE FROM conversations WHERE tenant_id = :t AND collection_id = :id"), params)
    return result.rowcount or 0


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class ConversationEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur."""

    def __init__(self) -> None:
        super().__init__(INSTANCE_NAME)

    @DBOS.workflow(name=ON_ASSISTANT_DELETED)
    async def on_assistant_deleted(self, tenant_id: str, assistant_id: str) -> int:
        return await _purge_assistant(tenant_id, assistant_id)

    @DBOS.workflow(name=ON_COLLECTION_DELETED)
    async def on_collection_deleted(self, tenant_id: str, collection_id: str) -> int:
        return await _purge_collection(tenant_id, collection_id)

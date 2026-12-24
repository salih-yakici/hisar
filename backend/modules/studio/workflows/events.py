"""studio'nun olay tüketicisi (HS adım 3, K2): koleksiyon silinince asistanların ve genel sohbetin (GY) o koleksiyona
bağı kalkar.

FK yerine olay (B1, B4): bağ studio'nun tablosu, temizliği studio yapar. Tek DBOS transaction'ı; iki kez gelse de
sonuç aynı (silinecek bağ kalmaz). Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy import text

from hisar_core.db import affected
from hisar_core.durable import INSTANCE_NAME, datasource
from modules.studio.contract import EVENTS_CLASS, ON_COLLECTION_DELETED

_UNLINK = (text("DELETE FROM assistant_collections WHERE tenant_id = :t AND collection_id = :c"),
           text("DELETE FROM general_assistant_collections WHERE tenant_id = :t AND collection_id = :c"))   # GY


@datasource.transaction
async def _unlink(tenant_id: str, collection_id: str) -> int:
    """Asistanların ve genel sohbetin o koleksiyona bağı, tek transaction'da."""
    params = {"t": UUID(tenant_id), "c": UUID(collection_id)}
    return sum([await affected(datasource.session(), sql, params) for sql in _UNLINK])


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class StudioEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.portal_api.main) `launch`'tan önce kurulur."""

    def __init__(self) -> None:
        super().__init__(INSTANCE_NAME)

    @DBOS.workflow(name=ON_COLLECTION_DELETED)
    async def on_collection_deleted(self, tenant_id: str, collection_id: str) -> int:
        return await _unlink(tenant_id, collection_id)

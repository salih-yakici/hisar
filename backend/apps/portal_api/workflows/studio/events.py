"""studio'nun olay tüketicisi (HS adım 3, K2): koleksiyon silinince asistanların o koleksiyona bağı kalkar.

FK yerine olay (B1, B4): bağ studio'nun tablosu, temizliği studio yapar. Tek DBOS transaction'ı; iki kez gelse de
sonuç aynı (silinecek bağ kalmaz). Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS
from sqlalchemy import text

from apps.portal_api.ports import ON_COLLECTION_DELETED_STUDIO
from hisar_core.durable import datasource


@datasource.transaction
async def _unlink(tenant_id: str, collection_id: str) -> int:
    result = await datasource.session().execute(text(
        "DELETE FROM assistant_collections WHERE tenant_id = :t AND collection_id = :c"),
        {"t": UUID(tenant_id), "c": UUID(collection_id)})
    return result.rowcount or 0


@DBOS.workflow(name=ON_COLLECTION_DELETED_STUDIO)
async def on_collection_deleted(tenant_id: str, collection_id: str) -> int:
    return await _unlink(tenant_id, collection_id)

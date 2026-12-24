"""studio'nun `knowledge.collection_deleted` tüketicisi, genel sohbet bağı (GY; ANAYASA §9 kullanıcı tarafı, ADR-060).

Koleksiyon silinince genel sohbetin o koleksiyona bağı da asistan bağıyla aynı transaction'da kalkar; öteki bağ ve
başka kurumun bağı kalır. Olay iki kez gelse de sonuç aynı.
"""
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.db import tenant_session
from modules.knowledge.contract import CollectionDeleted
from tests.contracts.deletion_support import consumers, count, publish, tidy, wait, world

_LINK = "INSERT INTO general_assistant_collections (tenant_id, collection_id) VALUES (:t, :c)"
_UNLINK = "DELETE FROM general_assistant_collections WHERE tenant_id = :t AND collection_id = ANY(:ids)"
_LINKED = "SELECT count(*) FROM general_assistant_collections WHERE tenant_id = :t AND collection_id = :c"


async def test_collection_deleted_unlinks_general_chat(app_engine, urls, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    ids = await world(sessions, acme["tenant"], acme["user"])
    kept = uuid.uuid4()
    async with tenant_session(sessions, acme["tenant"]) as s:
        for c in (ids["collection"], kept):
            await s.execute(text(_LINK), {"t": acme["tenant"], "c": c})
    async with tenant_session(sessions, globex["tenant"]) as s:          # başka kurumda aynı kimlik (FK yok)
        await s.execute(text(_LINK), {"t": globex["tenant"], "c": ids["collection"]})
    event = CollectionDeleted(acme["tenant"], ids["collection"])
    try:
        async with consumers(app_engine):
            for _ in range(2):
                await publish(sessions, client, acme["tenant"], event,
                              "DELETE FROM collections WHERE tenant_id = :t AND id = :id", ids["collection"])
            await wait(event)
        assert await count(sessions, acme["tenant"], _LINKED, c=ids["collection"]) == 0
        assert await count(sessions, acme["tenant"], _LINKED, c=kept) == 1
        assert await count(sessions, globex["tenant"], _LINKED, c=ids["collection"]) == 1
    finally:
        client.destroy()
        for tenant, mine in ((acme["tenant"], [ids["collection"], kept]), (globex["tenant"], [ids["collection"]])):
            async with tenant_session(sessions, tenant) as s:            # yalnızca bu testin bağları; tohum kalır
                await s.execute(text(_UNLINK), {"t": tenant, "ids": mine})
        await tidy(sessions, acme["tenant"], ids)

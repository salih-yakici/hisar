"""knowledge.collection_deleted (ANAYASA §9 sözleşme testi, kullanıcı tarafı; HS adım 3).

studio: asistanın o koleksiyona bağı kalkar, asistan kalır. conversations: koleksiyonla açılan konuşma ve geri
bildirimi silinir, asistanla açılan kalır. Olay iki kez gelse de sonuç aynı; başka kiracıya dokunulmaz.
"""
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from modules.knowledge.contract import CollectionDeleted
from tests.contracts.deletion_support import consumers, count, publish, tidy, wait, world


async def test_collection_deleted_reaches_studio_and_conversations_once(app_engine, urls, tenants):
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    ids = await world(sessions, acme["tenant"], acme["user"])
    event = CollectionDeleted(acme["tenant"], ids["collection"])
    try:
        async with consumers(app_engine):
            for _ in range(2):                                   # iki kez yayımlansa da tüketici bir kez
                await publish(sessions, client, acme["tenant"], event,
                              "DELETE FROM collections WHERE tenant_id = :t AND id = :id", ids["collection"])
            await wait(event)
    finally:
        client.destroy()
    t = acme["tenant"]
    assert await count(sessions, t, "SELECT count(*) FROM assistant_collections WHERE tenant_id = :t "
                                    "AND collection_id = :c", c=ids["collection"]) == 0
    assert await count(sessions, t, "SELECT count(*) FROM assistants WHERE tenant_id = :t AND id = :a",
                       a=ids["assistant"]) == 1
    assert await count(sessions, t, "SELECT count(*) FROM conversations WHERE tenant_id = :t AND id = :c",
                       c=ids["by_collection"]) == 0
    assert await count(sessions, t, "SELECT count(*) FROM message_feedback WHERE tenant_id = :t "
                                    "AND collection_id = :c", c=ids["collection"]) == 0
    assert await count(sessions, t, "SELECT count(*) FROM conversations WHERE tenant_id = :t AND id = :c",
                       c=ids["by_assistant"]) == 1
    await tidy(sessions, t, ids)

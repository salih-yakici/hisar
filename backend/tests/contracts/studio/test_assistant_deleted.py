"""studio.assistant_deleted (ANAYASA §9 sözleşme testi, kullanıcı tarafı; HS adım 3).

conversations: asistanla açılan konuşma ve geri bildirimi silinir; koleksiyonla açılan kalır.
evaluation (H19): asistanın değerlendirme seti, koşuları (sonuçlarıyla) ve kayıtlı araç şemaları silinir.
"""
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from modules.studio.contract import AssistantDeleted
from tests.contracts.deletion_support import consumers, count, publish, tidy, wait, world


async def test_assistant_deleted_purges_its_conversations(app_engine, urls, tenants):
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    client = durable.make_client(urls["app"], instances=WORKFLOW_CLASSES)
    ids = await world(sessions, acme["tenant"], acme["user"])
    event = AssistantDeleted(acme["tenant"], ids["assistant"])
    try:
        async with consumers(app_engine):
            await publish(sessions, client, acme["tenant"], event,
                          "DELETE FROM assistants WHERE tenant_id = :t AND id = :id", ids["assistant"])
            await wait(event)
    finally:
        client.destroy()
    t = acme["tenant"]
    assert await count(sessions, t, "SELECT count(*) FROM conversations WHERE tenant_id = :t AND id = :c",
                       c=ids["by_assistant"]) == 0
    assert await count(sessions, t, "SELECT count(*) FROM message_feedback WHERE tenant_id = :t "
                                    "AND assistant_id = :a", a=ids["assistant"]) == 0
    assert await count(sessions, t, "SELECT count(*) FROM conversations WHERE tenant_id = :t AND id = :c",
                       c=ids["by_collection"]) == 1
    for table in ("eval_cases", "eval_runs", "assistant_mock_tools"):
        assert await count(sessions, t, f"SELECT count(*) FROM {table} WHERE tenant_id = :t AND assistant_id = :a",
                           a=ids["assistant"]) == 0, table
    assert await count(sessions, t, "SELECT count(*) FROM eval_results WHERE tenant_id = :t AND run_id = :r",
                       r=ids["eval_run"]) == 0
    await tidy(sessions, t, ids)

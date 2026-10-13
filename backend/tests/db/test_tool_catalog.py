"""ADR-048 gerçek SQL: araç kataloğu (portal yazar, ingest gömer, ajan okur ve sıralar), webhook teslim kaydı,
çalıştırmanın atomik alınması; kiracı ayrımı."""
import uuid

from sqlalchemy import text

from agent_service.adapters.runs_db import DbRunStore
from agent_service.adapters.webhooks_db import DbWebhooks
from hisar_core.db import tenant_session
from hisar_core.durable import make_client
from ingest_worker.workflows.connections.tool_catalog import PgToolCatalogScope
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.platform.adapters.pg_audit import PgAuditLog
from portal_api.domain.mcp import McpTool
from portal_api.repositories.mcp import PgMcpRepository


def _vec(i: int) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    return v


async def _connection(sessions, tenant) -> uuid.UUID:
    async with tenant_session(sessions, tenant) as s:
        cid = (await s.execute(text("SELECT id FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"),
                               {"t": tenant})).scalar_one()
        await s.execute(text("""UPDATE mcp_connections SET status = 'approved',
                                enabled_tools = ARRAY['izin_bakiyesi', 'arac_1', 'arac_2'],
                                write_tools = ARRAY['izin_talebi'] WHERE tenant_id = :t AND id = :c"""),
                        {"t": tenant, "c": cid})
    return cid


async def test_catalog_write_embed_read_rank_and_isolation(app_sessions, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid = await _connection(app_sessions, acme)
    tools = [McpTool("izin_bakiyesi", None, "Kalan izin", True, input_schema={"type": "object"}),
             McpTool("arac_1", None, "Birinci", True, input_schema={"type": "object"}),
             McpTool("arac_2", None, "İkinci", True, input_schema={"type": "object"}),
             McpTool("izin_talebi", None, "Talep", False, input_schema={"type": "object"}),
             McpTool("kapali", None, "Açılmamış", True, input_schema={"type": "object"})]
    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).save_catalog(cid, tools)
    # ingest-worker: gömmesi olmayanları bulur ve yazar
    async with PgToolCatalogScope(app_sessions)(acme) as jobs:
        pending = await jobs.unembedded_tools(100)
        assert {n for _, n, _ in pending} == {t.name for t in tools}
        assert any("İK sistemi" in txt for _, _, txt in pending)
        await jobs.set_tool_embeddings([(c, n, _vec(i)) for i, (c, n, _) in enumerate(sorted(pending))])
    directory = PgToolCatalog(app_sessions, PgAuditLog)
    opened = await directory.tools(acme, ("ik-sistemi",))
    assert {t.name for t in opened} == {"izin_bakiyesi", "arac_1", "arac_2", "izin_talebi"}    # kapalı yok
    assert all(t.embedded for t in opened)
    order = sorted(n for _, n, _ in pending)
    target = order.index("arac_2")
    ranked = await directory.rank(acme, ("ik-sistemi",), _vec(target), 2)
    assert ranked[0][:2] == ("ik-sistemi", "arac_2") and ranked[0][2] > 0.99
    # Açıklama değişince gömme düşer (yeniden gömülür); listeden çıkan araç silinir
    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).save_catalog(cid, [*tools[:2], McpTool("arac_2", None, "Değişti", True,
                                                                               input_schema={"type": "object"})])
    async with PgToolCatalogScope(app_sessions)(acme) as jobs:
        assert [n for _, n, _ in await jobs.unembedded_tools(100)] == ["arac_2"]
    assert {t.name for t in await directory.tools(acme, ("ik-sistemi",))} == {"izin_bakiyesi", "arac_1", "arac_2"}
    assert await directory.tools(globex, ("ik-sistemi",)) == []          # globex'in bağlantısı onaylı değil


async def test_webhook_record_suspends_after_failures(app_sessions, owner_engine, urls, tenants):
    acme = tenants["acme"]["tenant"]
    client = make_client(urls["app"])
    hooks = DbWebhooks(app_sessions, PgAuditLog, client)
    async with tenant_session(app_sessions, acme) as s:
        await s.execute(text("UPDATE tenant_webhooks SET status = 'active', failures = 0 WHERE tenant_id = :t"),
                        {"t": acme})
    (webhook_id,) = await hooks.subscribers(acme, "run.completed")
    assert await hooks.subscribers(acme, "run.failed") == []
    suspended = False
    for _ in range(3):
        did = await hooks.add_delivery(acme, webhook_id, "run.completed", {"id": "evt"})
        d = await hooks.delivery(acme, did)
        assert d["url"] == "https://x.test/h" and d["secret"] == "whsec_x"
        suspended = await hooks.record(acme, did, False, 6, "HTTP 500", True, 3)
    client.destroy()
    assert suspended and await hooks.subscribers(acme, "run.completed") == []
    async with owner_engine.connect() as conn:          # teslim işi kayıtla aynı transaction'da kuyrukta (H17)
        queued = (await conn.execute(text("SELECT queue_name FROM dbos.workflow_status WHERE workflow_uuid = :id"),
                                     {"id": f"wh:{did}"})).scalar_one()
    assert queued == "webhook"
    async with tenant_session(app_sessions, acme) as s:
        audit = (await s.execute(text("SELECT count(*) FROM audit_log WHERE tenant_id = :t "
                                      "AND action = 'webhook.suspended'"), {"t": acme})).scalar_one()
    assert audit >= 1


async def test_run_claim_is_atomic(app_sessions, tenants):
    acme = tenants["acme"]["tenant"]
    store = DbRunStore(app_sessions)
    run = await store.create(acme, "d" * 24, None, "assistant:x", "queued", {"messages": []})
    first, second = await store.claim(acme, run.id), await store.claim(acme, run.id)
    assert first is not None and first.status == "running" and second is None
    assert await store.status(acme, run.id) == "running"

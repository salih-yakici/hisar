"""MCP bağlantıları (göç 0014): RLS'li tablo, operatör kuyruğu tetikleyicisi, agent-service onaylı süzgeci."""
from sqlalchemy import text

from hisar_core.db import tenant_session
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.platform.adapters.pg_audit import PgAuditLog


async def test_queue_follows_status_and_agent_sees_only_approved(app_sessions, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:
        repo = PgMcpRepository(s, acme)
        cid = await repo.create("crm", "CRM", None, "https://mcp.acme.example.com/", "kurum-ici", "hacme_crm",
                                "srv-1", None)
    directory = PgToolCatalog(app_sessions, PgAuditLog)
    assert await directory.approved(acme, ("crm", "ik-sistemi")) == []                # hepsi bekliyor

    async with owner_engine.connect() as conn:                                         # kuyruk tetikleyiciyle dolar
        row = (await conn.execute(text("SELECT status, url FROM mcp_review_queue WHERE connection_id = :i"),
                                  {"i": cid})).one()
    assert (row.status, row.url) == ("pending", "https://mcp.acme.example.com/")

    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).set_status(cid, "approved", None)
    assert [m.server_name for m in await directory.approved(acme, ("crm",))] == ["hacme_crm"]
    globex = tenants["globex"]["tenant"]
    assert await directory.approved(globex, ("crm",)) == []                            # başka kiracı görmez

    async with tenant_session(app_sessions, acme) as s:
        await PgMcpRepository(s, acme).delete(cid)
    async with owner_engine.connect() as conn:
        assert (await conn.execute(text("SELECT count(*) FROM mcp_review_queue WHERE connection_id = :i"),
                                   {"i": cid})).scalar_one() == 0

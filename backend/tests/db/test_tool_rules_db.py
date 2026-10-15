"""ADR-049 gerçek SQL: kurum araç kuralları — portal deposu (ekle, sırala, güncelle), ajanın okuduğu süzülü liste
(etkin, bağlantı kısa adı), denetim kaydı, bağlantı silinince kuralların gitmesi, kiracı ayrımı."""
from sqlalchemy import text

from hisar_core.db import tenant_session
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.adapters.pg_tool_rules import PgToolRuleRepository
from modules.connections.contract import Condition, ToolRule
from modules.platform.adapters.pg_audit import PgAuditLog


async def test_rules_crud_agent_read_and_cascade(app_sessions, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    async with tenant_session(app_sessions, acme) as s:
        cid = (await s.execute(text("SELECT id FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"),
                               {"t": acme})).scalar_one()
        repo = PgToolRuleRepository(s, acme)
        seeded = await repo.list()
        rule = ToolRule(None, "Uzun izin", "ik-sistemi", "izin_talebi",
                        (Condition("gun", "gte", "5"), Condition("tur", "in", ["yıllık", "mazeret"])), "approve",
                        "İK onayı gerekir", ("ik-asistani",), ("api",))
        new_id = await repo.create(rule, cid, "u-1")
        off_id = await repo.create(ToolRule(None, "Kapalı", "ik-sistemi", "*", (), "deny", enabled=False), cid, "u-1")
        saved = await repo.get(new_id)
        assert saved is not None and saved.conditions == rule.conditions and saved.position == len(seeded)
        assert saved.assistants == ("ik-asistani",) and saved.channels == ("api",)
        await repo.reorder([new_id, off_id, *(r.id for r in seeded)])
        await repo.update(new_id, ToolRule(new_id, "Uzun izin!", "ik-sistemi", "izin_talebi", (), "deny"), cid)
        assert [r.name for r in await repo.list()][:2] == ["Uzun izin!", "Kapalı"]

    directory = PgToolCatalog(app_sessions, PgAuditLog)
    agent_rules = await directory.rules(acme, ("ik-sistemi",))
    assert [r.name for r in agent_rules][0] == "Uzun izin!" and "Kapalı" not in {r.name for r in agent_rules}
    assert await directory.rules(acme, ("baska",)) == []
    assert {r.name for r in await directory.rules(globex, ("ik-sistemi",))} == {"Gün sınırı"}   # yalnızca kendi
    await directory.record_rule(acme, new_id, "izin_talebi", "deny")
    async with tenant_session(app_sessions, acme) as s:
        detail = (await s.execute(text("SELECT detail FROM audit_log WHERE tenant_id = :t AND resource = :r "
                                       "AND action = 'tool_rule.applied'"), {"t": acme, "r": str(new_id)})).scalar_one()
        assert detail == {"tool": "izin_talebi", "effect": "deny"}                    # argüman yok (ANAYASA §7.7)
        # Bağlantı silinince kurallar da gider (FK CASCADE); seed'i geri koy
        await s.execute(text("DELETE FROM tool_rules WHERE tenant_id = :t AND id IN (:a, :b)"),
                        {"t": acme, "a": new_id, "b": off_id})
    async with tenant_session(app_sessions, globex) as s:
        await s.execute(text("SAVEPOINT x"))
        await s.execute(text("DELETE FROM mcp_connections WHERE tenant_id = :t AND slug = 'ik-sistemi'"),
                        {"t": globex})
        assert (await s.execute(text("SELECT count(*) FROM tool_rules WHERE tenant_id = :t"),
                                {"t": globex})).scalar_one() == 0
        await s.execute(text("ROLLBACK TO SAVEPOINT x"))

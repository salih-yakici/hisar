"""Bekleme ifadeleri şeması (göç 0096): merkezi satırları yalnızca operatör günceller (ekleme / silme yok), uygulama
rolü okur, hata ayıklama rolü görmez; kurumun ifadesi kiracının (RLS), değişiklik denetim kaydında."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.studio.adapters.cached_wait_phrases import CachedWaitPhrases
from modules.studio.adapters.pg_wait_phrases import PgCentralWaitPhrases, PgTenantWaitPhrases
from modules.studio.contract import WAIT_KINDS


async def test_central_rows_are_fixed_ops_updates_app_reads_debug_blind(ops_engine, app_engine, ro_engine):
    central = PgCentralWaitPhrases(ops_engine)
    before = {p.kind: p for p in await central.list()}
    assert set(before) == set(WAIT_KINDS) and before["silence"].status_line is None
    try:
        updated = await central.update("documents", "Dokümanlarda arıyor", ("Bakıyorum.",), "ops:ali")
        assert (updated.status_line, updated.phrases, updated.updated_by) == ("Dokümanlarda arıyor", ("Bakıyorum.",),
                                                                         "ops:ali")
        for sql in ("INSERT INTO wait_phrases (kind, phrases, updated_by) VALUES ('general', '{x}', 'x')",
                    "DELETE FROM wait_phrases WHERE kind = 'general'"):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with ops_engine.begin() as conn:
                    await conn.execute(text(sql))
        with pytest.raises(DBAPIError, match="permission denied"):
            async with app_engine.begin() as conn:
                await conn.execute(text("UPDATE wait_phrases SET status = 'x'"))
        with pytest.raises(DBAPIError, match="permission denied"):
            async with ro_engine.connect() as conn:
                await conn.execute(text("SELECT 1 FROM wait_phrases"))
    finally:
        old = before["documents"]
        await central.update("documents", old.status_line, old.phrases, old.updated_by)


async def test_tenant_phrases_are_isolated_audited_and_merged(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = PgTenantWaitPhrases(sessions, PgAuditLog)
    try:
        await store.save(acme, "silence", None, ("Hâlâ orada mısınız efendim?",), "kc-a")
        assert set(await store.own(acme)) == {"silence"} and await store.own(globex) == {}
        acme_phrases = await CachedWaitPhrases(store).effective(acme)
        globex_phrases = await CachedWaitPhrases(store).effective(globex)
        assert acme_phrases["silence"].phrases == ("Hâlâ orada mısınız efendim?",)
        assert globex_phrases["silence"].phrases != acme_phrases["silence"].phrases
        async with tenant_session(sessions, acme) as s:
            actions = (await s.execute(text("""SELECT action FROM audit_log WHERE tenant_id = :t
                                                 AND action LIKE 'tenant.wait_phrases%'"""), {"t": acme})).scalars()
            assert "tenant.wait_phrases_changed" in set(actions)
        await store.reset(acme, "silence", "kc-a")
        assert await store.own(acme) == {}
    finally:
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM tenant_wait_phrases WHERE tenant_id = :t"), {"t": acme})

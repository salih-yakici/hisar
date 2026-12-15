"""Aşama 0.2 kabul testleri: rol ayrımı ve RLS (ADR-010, docs/02-veri-modeli.md)."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import make_engine, tenant_session
from tests.fixtures.db import TENANT_TABLES


def _tenant_col(table: str) -> str:
    return "id" if table == "tenants" else "tenant_id"


@pytest.mark.parametrize("table", TENANT_TABLES)
async def test_app_without_context_sees_zero_rows(app_engine, tenants, table):
    """ADR-010 doğrulaması: bağlam yoksa veri var olsa bile sıfır satır."""
    async with app_engine.connect() as conn:
        assert (await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar() == 0


@pytest.mark.parametrize("table", TENANT_TABLES)
async def test_context_sees_only_own_tenant(app_sessions, tenants, table):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    col = _tenant_col(table)
    async with tenant_session(app_sessions, acme) as s:
        total = (await s.execute(text(f"SELECT count(*) FROM {table}"))).scalar()
        own = (await s.execute(text(f"SELECT count(*) FROM {table} WHERE {col} = :t"), {"t": acme})).scalar()
        other = (await s.execute(text(f"SELECT count(*) FROM {table} WHERE {col} = :t"), {"t": globex})).scalar()
    assert total == own >= 1
    assert other == 0


async def test_chunk_content_does_not_cross_tenants(app_sessions, tenants):
    """Vektör/FTS aramasının üzerine oturduğu tablo: başka kiracının içeriği dönmez."""
    async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
        rows = (await s.execute(text("SELECT content FROM chunks WHERE tsv @@ to_tsquery('turkish', 'sözleşme')"))).scalars().all()
    assert rows and all("acme" in r for r in rows)


async def test_insert_for_other_tenant_rejected(app_sessions, tenants):
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
            await s.execute(
                text("INSERT INTO collections (tenant_id, name) VALUES (:t, 'sızma')"),
                {"t": tenants["globex"]["tenant"]},
            )


async def test_move_row_to_other_tenant_rejected(app_sessions, tenants):
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
            await s.execute(
                text("UPDATE collections SET tenant_id = :other WHERE id = :id"),
                {"other": tenants["globex"]["tenant"], "id": tenants["acme"]["collection"]},
            )


async def test_other_tenant_rows_not_updatable(app_sessions, tenants):
    async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
        result = await s.execute(
            text("UPDATE collections SET name = 'ele geçirildi' WHERE id = :id"),
            {"id": tenants["globex"]["collection"]},
        )
    assert result.rowcount == 0


async def test_force_applies_to_owner(owner_engine, tenants):
    """FORCE olmadan tablo sahibi politikayı atlar."""
    async with owner_engine.connect() as conn:
        assert (await conn.execute(text("SELECT count(*) FROM chunks"))).scalar() == 0


async def test_context_does_not_leak_through_pool(urls, tenants):
    """Tek bağlantılı havuz: işlem bitince bağlam düşmeli, sonraki istek görmemeli."""
    engine = make_engine(urls["app"], pool_size=1, max_overflow=0)
    try:
        sessions = async_sessionmaker(engine)
        async with tenant_session(sessions, tenants["acme"]["tenant"]) as s:
            assert (await s.execute(text("SELECT count(*) FROM chunks"))).scalar() >= 1
        async with engine.connect() as conn:
            leaked = (await conn.execute(text("SELECT current_setting('app.tenant_id', true)"))).scalar()
            count = (await conn.execute(text("SELECT count(*) FROM chunks"))).scalar()
        assert not leaked
        assert count == 0
    finally:
        await engine.dispose()


async def test_garbage_context_does_not_widen_access(app_sessions, tenants):
    """Var olmayan kiracı id'si → sıfır satır."""
    async with tenant_session(app_sessions, uuid.uuid4()) as s:
        assert (await s.execute(text("SELECT count(*) FROM chunks"))).scalar() == 0


@pytest.mark.parametrize("stmt", ["UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log", "TRUNCATE audit_log"])
async def test_audit_log_is_append_only(app_sessions, tenants, stmt):
    with pytest.raises(DBAPIError, match="permission denied"):
        async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
            await s.execute(text(stmt))


async def test_audit_log_insert_allowed(app_sessions, tenants):
    async with tenant_session(app_sessions, tenants["acme"]["tenant"]) as s:
        await s.execute(
            text("INSERT INTO audit_log (tenant_id, actor_type, action) VALUES (:t, 'user', 'test')"),
            {"t": tenants["acme"]["tenant"]},
        )


@pytest.mark.parametrize("stmt", [
    "CREATE TABLE sizma (id int)",
    "ALTER TABLE chunks DISABLE ROW LEVEL SECURITY",
    "DROP POLICY chunks_tenant ON chunks",
    "SELECT * FROM alembic_version",
])
async def test_app_role_cannot_change_schema(app_engine, stmt):
    with pytest.raises(DBAPIError, match="permission denied|must be owner"):
        async with app_engine.begin() as conn:
            await conn.execute(text(stmt))


async def test_roles_cannot_bypass_rls(owner_engine):
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT rolname, rolbypassrls, rolsuper FROM pg_roles "
            "WHERE rolname IN ('hisar_owner', 'hisar_app', 'hisar_ro')"
        ))).all()
    assert len(rows) == 3
    assert all(not bypass and not superuser for _, bypass, superuser in rows)


# Bilerek RLS'siz: kiracılar arası izdüşüm, hisar_app'e kapalı (ADR-014).
# Buraya ekleme yapmak security onayı ister.
# Tetikleyiciyle beslenen izdüşümler: hisar_app okuyamaz (aşağıdaki test), yalnızca operatör rolü
NO_RLS_BY_DESIGN = {"tenant_directory", "tenant_members", "mcp_review_queue",
                    # Telefon numarası eşlemesi ve işlem kaydı: tenant_directory deseni (ADR-106);
                    # hisar_app ve hisar_ro okuyamaz, çözümleme yalnızca SECURITY DEFINER fonksiyonla;
                    # security onayı docs/denetim/2026-12-15-tel.md
                    "voice_phone_numbers", "voice_phone_number_events"}


async def test_every_tenant_table_has_forced_rls(owner_engine):
    """Meta-test: tenant_id sütunu olan her tablo RLS + FORCE + politika taşımalı.

    İleride RLS'i unutan bir göç burada yakalanır.
    """
    async with owner_engine.connect() as conn:
        rows = (await conn.execute(text("""
            SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                   (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS policies
            FROM pg_class c
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
              AND (c.relname = 'tenants' OR EXISTS (
                    SELECT 1 FROM pg_attribute a
                    WHERE a.attrelid = c.oid AND a.attname = 'tenant_id' AND NOT a.attisdropped))
        """))).all()
    assert {r.relname for r in rows} >= set(TENANT_TABLES)
    missing = [r.relname for r in rows
               if r.relname not in NO_RLS_BY_DESIGN
               and not (r.relrowsecurity and r.relforcerowsecurity and r.policies)]
    assert missing == []


async def test_app_role_cannot_read_mcp_review_queue(app_engine, tenants):
    """Göç 0014: kiracılar arası MCP onay kuyruğu uygulama rolüne kapalı (yalnızca hisar_ops okur)."""
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError, match="permission denied"):
        async with app_engine.connect() as conn:
            await conn.execute(text("SELECT count(*) FROM mcp_review_queue"))


# Telefon numarası eşlemesi (göç 0117, ADR-106): tenant_directory deseni — tablolar hisar_app ve hisar_ro'ya kapalı,
# çözümleme yalnızca SECURITY DEFINER fonksiyonla; fonksiyonlar PUBLIC'e kapalı, hisar_app'e açık (TEL S1, S2).
PHONE_TABLES = ("voice_phone_numbers", "voice_phone_number_events")
PHONE_CALLS = ("SELECT * FROM voice_phone_route('905550000000')", "SELECT * FROM voice_phone_assistant_refs()")


@pytest.mark.parametrize("table", PHONE_TABLES)
async def test_phone_tables_closed_to_app_and_ro(app_engine, ro_engine, table):
    for engine in (app_engine, ro_engine):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with engine.connect() as conn:
                await conn.execute(text(f"SELECT count(*) FROM {table}"))


@pytest.mark.parametrize("call", PHONE_CALLS)
async def test_phone_functions_callable_by_app_not_ro(app_engine, ro_engine, call):
    async with app_engine.connect() as conn:
        await conn.execute(text(call))
    with pytest.raises(DBAPIError, match="permission denied"):
        async with ro_engine.connect() as conn:
            await conn.execute(text(call))


async def test_phone_assistant_refs_reads_tenant_from_session(owner_engine, app_engine, app_sessions, tenants):
    """S2: kurum oturumdan okunur; bağlamsız çağrı boş, başka kurumun eşlemesi görünmez."""
    acme, globex, assistant = tenants["acme"]["tenant"], tenants["globex"]["tenant"], uuid.uuid4()
    number = f"90{uuid.uuid4().int % 10**10:010d}"
    async with owner_engine.begin() as conn:
        await conn.execute(text("INSERT INTO voice_phone_numbers (number, tenant_id, assistant_id, created_by) "
                                "VALUES (:n, :t, :a, 'ops:test')"), {"n": number, "t": acme, "a": assistant})
    try:
        async with app_engine.connect() as conn:
            assert (await conn.execute(text("SELECT * FROM voice_phone_assistant_refs()"))).all() == []
            route = (await conn.execute(text("SELECT * FROM voice_phone_route(:n)"), {"n": number})).one()
            assert (route.tenant_id, route.assistant_id) == (acme, assistant)
        async with tenant_session(app_sessions, acme) as s:
            assert assistant in (await s.execute(text("SELECT * FROM voice_phone_assistant_refs()"))).scalars().all()
        async with tenant_session(app_sessions, globex) as s:
            assert assistant not in (await s.execute(text("SELECT * FROM voice_phone_assistant_refs()"))).scalars().all()
    finally:
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM voice_phone_numbers WHERE number = :n"), {"n": number})

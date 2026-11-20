"""Göç 0008: çapraz kiracı bağı veritabanında imkânsız (FK denetimi RLS'i atlar)."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from hisar_core.db import make_engine
from tests.fixtures.db import _url


@pytest.fixture
async def superuser_engine(migrated):
    """RLS'i atlayan rol: yalnızca FK'nin kendisini sınamak için (uygulama asla bununla bağlanmaz)."""
    engine = make_engine(_url(migrated, "hisar"))
    yield engine
    await engine.dispose()


async def _tenant(conn, slug):
    tid = uuid.uuid4()
    await conn.execute(text("INSERT INTO tenants (id, name, slug, status) VALUES (:i, :s, :s, 'active')"),
                       {"i": tid, "s": slug})
    return tid


async def test_document_cannot_point_to_other_tenants_collection(superuser_engine):
    async with superuser_engine.begin() as conn:
        a, b = await _tenant(conn, f"fk-a-{uuid.uuid4().hex[:6]}"), await _tenant(conn, f"fk-b-{uuid.uuid4().hex[:6]}")
        col_b = (await conn.execute(text("INSERT INTO collections (tenant_id, name) VALUES (:t, 'b') RETURNING id"),
                                    {"t": b})).scalar_one()
        with pytest.raises(IntegrityError):
            async with conn.begin_nested():
                await conn.execute(text("""INSERT INTO documents (tenant_id, collection_id, filename, mime_type, object_key)
                                           VALUES (:a, :c, 'x.pdf', 'application/pdf', 'k')"""), {"a": a, "c": col_b})
        await conn.rollback()


async def test_chunk_cannot_point_to_other_tenants_document(superuser_engine):
    async with superuser_engine.begin() as conn:
        a, b = await _tenant(conn, f"fk-c-{uuid.uuid4().hex[:6]}"), await _tenant(conn, f"fk-d-{uuid.uuid4().hex[:6]}")
        col_a = (await conn.execute(text("INSERT INTO collections (tenant_id, name) VALUES (:t, 'a') RETURNING id"),
                                    {"t": a})).scalar_one()
        col_b = (await conn.execute(text("INSERT INTO collections (tenant_id, name) VALUES (:t, 'b') RETURNING id"),
                                    {"t": b})).scalar_one()
        doc_b = (await conn.execute(text("""INSERT INTO documents (tenant_id, collection_id, filename, mime_type, object_key)
                                            VALUES (:b, :c, 'y.pdf', 'application/pdf', 'k') RETURNING id"""),
                                    {"b": b, "c": col_b})).scalar_one()
        with pytest.raises(IntegrityError):
            async with conn.begin_nested():
                await conn.execute(text("""INSERT INTO chunks (tenant_id, collection_id, document_id, document_version,
                                             ordinal, content, embedding)
                                           VALUES (:a, :ca, :d, 1, 0, 'x', array_fill(0, ARRAY[1024])::vector)"""),
                                   {"a": a, "ca": col_a, "d": doc_b})
        await conn.rollback()


async def test_assistant_cannot_bind_or_read_other_tenants_collection(app_sessions, tenants):
    """FK kalktı (göç 0048, HS): başka kiracının koleksiyonu yazarken reddedilir (sahibin kapsamında aranır, RLS
    görünmez kılar) ve ham bir bağ satırı bile o koleksiyonun verisine eriştirmez (RLS)."""
    import pytest
    from sqlalchemy import text

    from apps.portal_api.wiring.transaction import PgTenantScope
    from hisar_core.config import get_settings
    from hisar_core.db import tenant_session
    from hisar_core.errors import AppError
    from hisar_core.limits import load_defaults
    from modules.connections.adapters.pg_tables import PgConnectionsTables
    from modules.conversations.adapters.pg_tables import PgConversationsTables
    from modules.harness.adapters.pg_tables import PgHarnessTables
    from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
    from modules.platform.adapters.pg_approvals import PgApprovals
    from modules.platform.adapters.pg_audit import PgAuditLog
    from modules.platform.adapters.pg_idempotency import PgIdempotency
    from modules.studio.adapters.pg_tables import PgStudioTables
    from modules.studio.services.checks import require_collections as _require_collections

    acme, globex = tenants["acme"], tenants["globex"]
    scope = PgTenantScope(app_sessions, load_defaults(get_settings().limits_file), audit=PgAuditLog,
                          approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    with pytest.raises(AppError) as e:
        async with scope(acme["tenant"]) as uow:
            await _require_collections(uow, (globex["collection"],))
    assert e.value.code == "collection_not_found"
    with pytest.raises(RuntimeError, match="geri al"):                 # ham bağ yazılsa bile (sonra geri alınır)
        async with tenant_session(app_sessions, acme["tenant"]) as s:
            await s.execute(text("INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id) "
                                 "VALUES (:t, :a, :c)"),
                            {"t": acme["tenant"], "a": acme["assistant"], "c": globex["collection"]})
            leaked = (await s.execute(text("SELECT count(*) FROM chunks WHERE collection_id = :c"),
                                      {"c": globex["collection"]})).scalar()
            assert leaked == 0
            raise RuntimeError("geri al")


async def test_embed_settings_cannot_point_to_other_tenants_assistant(superuser_engine):
    """Göç 0013: gömme ayarı bileşik FK ile yalnızca kendi kiracısının asistanına yazılır."""
    async with superuser_engine.begin() as conn:
        a, b = await _tenant(conn, f"fk-a-{uuid.uuid4().hex[:6]}"), await _tenant(conn, f"fk-b-{uuid.uuid4().hex[:6]}")
        asst_b = (await conn.execute(text(
            "INSERT INTO assistants (tenant_id, slug, name, definition) VALUES (:t, 'ik-asistani', 'İK', '{}') RETURNING id"),
            {"t": b})).scalar_one()
        with pytest.raises(IntegrityError):
            async with conn.begin_nested():
                await conn.execute(text("INSERT INTO assistant_embeds (tenant_id, assistant_id) VALUES (:a, :x)"),
                                   {"a": a, "x": asst_b})
        await conn.rollback()


_CASCADE_FKS = text("""
SELECT k.conrelid::regclass::text AS child, k.confrelid::regclass::text AS parent
FROM pg_constraint k WHERE k.contype = 'f' AND k.confdeltype = 'c'
  AND k.connamespace = 'public'::regnamespace""")
_TENANT_TABLES = text("""
SELECT c.table_name FROM information_schema.columns c
JOIN information_schema.tables t USING (table_schema, table_name)
WHERE c.table_schema = 'public' AND c.column_name = 'tenant_id' AND t.table_type = 'BASE TABLE'""")
# Bilerek kurumla silinmeyen: denetim kaydı yalnızca eklenir (ANAYASA, security Z12); dizin kopyası tetikleyiciyle
_NOT_CASCADED = {"audit_log", "tenant_directory"}


async def test_every_tenant_table_is_deleted_with_its_tenant(superuser_engine):
    """Kurum silinince satırı kalan tablo yok (göç 0103: evaluation'ın üç tablosu yetim kalıyordu). Kaskat doğrudan
    `tenants` FK'sıyla ya da kurumla kaskatlanan bir üst tablo üzerinden."""
    async with superuser_engine.connect() as conn:
        edges = (await conn.execute(_CASCADE_FKS)).all()
        tables = set((await conn.execute(_TENANT_TABLES)).scalars())
    cascaded, changed = {"tenants"}, True
    while changed:
        new = {child for child, parent in edges if parent in cascaded} - cascaded
        cascaded |= new
        changed = bool(new)
    assert sorted(tables - cascaded - _NOT_CASCADED) == []

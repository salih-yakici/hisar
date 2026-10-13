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


async def test_assistant_cannot_bind_other_tenants_collection(app_sessions, tenants):
    """Bileşik FK (göç 0011): RLS'i atlayan FK denetimi bile başka kiracının koleksiyonunu kabul etmez."""
    import pytest
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from hisar_core.db import tenant_session

    acme, globex = tenants["acme"], tenants["globex"]
    with pytest.raises(IntegrityError):
        async with tenant_session(app_sessions, acme["tenant"]) as s:
            await s.execute(text("INSERT INTO assistant_collections (tenant_id, assistant_id, collection_id) "
                                 "VALUES (:t, :a, :c)"),
                            {"t": acme["tenant"], "a": acme["assistant"], "c": globex["collection"]})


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

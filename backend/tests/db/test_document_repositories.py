"""Koleksiyon/doküman repository'leri gerçek Postgres'te: izolasyon, sürüm kilidi, CASCADE, ACL kopyası."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.errors import AppError
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import DocumentStatus
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)


@pytest.fixture
def scope(app_engine):
    return PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


async def _doc(uow, collection_id, name="a.pdf"):
    doc_id = uuid.uuid4()
    await uow.documents.create(doc_id, collection_id, name, "application/pdf", f"k/{doc_id}", 10, "h1", None)
    return doc_id


async def test_collection_isolation_and_unique_name(scope, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    name = f"Sözleşmeler-{uuid.uuid4().hex[:6]}"
    async with scope(acme) as uow:
        cid = await uow.collections.create(name, None, ())
    async with scope(globex) as uow:
        assert await uow.collections.get(cid) is None          # başka kiracı görmez
        await uow.collections.create(name, None, ())           # ad yalnızca kiracı içinde benzersiz
    with pytest.raises(AppError) as e:
        async with scope(acme) as uow:
            await uow.collections.create(name, None, ())
    assert e.value.code == "collection_name_taken"


async def test_versioning_lock_and_conflict(scope, tenants):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        cid = await uow.collections.create(f"v-{uuid.uuid4().hex[:6]}", None, ())
        did = await _doc(uow, cid)
        locked = await uow.documents.get_by_filename(cid, "a.pdf", lock=True)   # FOR UPDATE çalışır
        assert locked.version == 1 and locked.status is DocumentStatus.PENDING
        await uow.documents.new_version(did, 1, "application/pdf", "k/v2", 20, "h2", None)
        with pytest.raises(AppError) as e:
            await uow.documents.new_version(did, 1, "application/pdf", "k/v3", 30, "h3", None)
        assert e.value.code == "document_conflict"
        assert (await uow.documents.get(did)).version == 2
        with pytest.raises(AppError) as e:
            await _doc(uow, cid)                                 # aynı ad = aynı doküman
        assert e.value.code == "document_conflict"


async def test_group_change_updates_chunk_acl_and_delete_cascades(scope, tenants, app_engine):
    acme = tenants["acme"]["tenant"]
    async with scope(acme) as uow:
        cid = await uow.collections.create(f"acl-{uuid.uuid4().hex[:6]}", None, ())
        did = await _doc(uow, cid)
    async with scope(acme) as uow:
        s = uow.documents._s
        await s.execute(text("""INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal,
                                  content, embedding) VALUES (:t, :c, :d, 1, 0, 'madde 7', array_fill(0, ARRAY[1024])::vector)"""),
                        {"t": acme, "c": cid, "d": did})
        await uow.collections.update(cid, "yeni ad", "açıklama", ("hukuk",))
        acl = (await s.execute(text("SELECT acl_groups FROM chunks WHERE tenant_id = :t AND document_id = :d"),
                               {"t": acme, "d": did})).scalar_one()
        assert acl == ["hukuk"]
        assert (await uow.documents.get(did)).chunk_count == 1
        listed = await uow.collections.get(cid)
        assert (listed.document_count, listed.total_bytes) == (1, 10)
    async with scope(acme) as uow:
        await uow.collections.delete(cid)
        s = uow.documents._s
        left = (await s.execute(text("SELECT count(*) FROM chunks WHERE tenant_id = :t AND document_id = :d"),
                                {"t": acme, "d": did})).scalar_one()
        assert left == 0 and await uow.documents.get(did) is None

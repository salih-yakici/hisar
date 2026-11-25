"""ingest-worker SQL'i gerçek Postgres'te: sahiplenme, atomik sürüm değişimi, vektör, kiracı listesi."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_jobs import PgTenantJobScope
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.domain.chunking import Chunk
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_directory import PgTenantIds
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)
VEC = [0.01] * 1024


@pytest.fixture
def jobs(app_engine):
    return PgTenantJobScope(async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)


async def _doc(app_engine, tenant_id, groups=("ik",)):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenant_id) as uow:
        cid = await uow.collections.create(f"ingest-{uuid.uuid4().hex[:6]}", None, groups)
        did = uuid.uuid4()
        await uow.documents.create(did, cid, "s.txt", "text/plain", f"k/{did}/v1", 10, "h", None)
    return cid, did


async def _complete(j, doc, chunks, embeddings, pages, model) -> bool:
    """Alma servisinin tamamlama adımı (M2 adım 3): kilit + parça indeksi (port) + ready, tek işlemde."""
    locked = await j.lock_processing(doc)
    if locked is None:
        return False
    await j.index.replace(doc.id, doc.collection_id, doc.version, locked.acl_groups, chunks, embeddings, model,
                          active=locked.active)
    await j.mark_ready(doc, pages, len(chunks))
    return True


async def test_claim_complete_replaces_versions_atomically(jobs, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _doc(app_engine, acme)
    async with jobs(acme) as j:
        doc = await j.claim(did, 1)
        assert doc.attempts == 1 and doc.acl_groups == ("ik",)
        assert await j.claim(did, 1) is None                          # ikinci işçi alamaz
        ok = await _complete(j, doc, [Chunk("Madde 1 içerik", ("MADDE 1",), 1, 1), Chunk("Madde 2", (), None, None)],
                              [VEC, VEC], 3, "bge-m3")
        assert ok
    async with jobs(acme) as j:
        s = j._s
        rows = (await s.execute(text("""SELECT ordinal, heading_path, acl_groups, document_version, embedding_model
                                         FROM chunks WHERE tenant_id = :t AND document_id = :d ORDER BY ordinal"""),
                                {"t": acme, "d": did})).all()
        assert [(r.ordinal, r.heading_path, r.acl_groups, r.document_version) for r in rows] == [
            (0, ["MADDE 1"], ["ik"], 1), (1, None, ["ik"], 1)]
        status = (await s.execute(text("SELECT status, page_count FROM documents WHERE tenant_id = :t AND id = :d"),
                                  {"t": acme, "d": did})).one()
        assert tuple(status) == ("ready", 3)
        # Türkçe tam metin araması çalışıyor (tsv üretilmiş sütun)
        hit = (await s.execute(text("""SELECT count(*) FROM chunks WHERE tenant_id = :t
                                         AND tsv @@ plainto_tsquery('turkish', 'içerikler')"""), {"t": acme})).scalar_one()
        assert hit >= 1

    # yeni sürüm: eski parçalar yeni sürüm ready olana kadar kalır, sonra tek işlemde yer değiştirir
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(acme) as uow:
        await uow.documents.new_version(did, 1, "text/plain", f"k/{did}/v2", 11, "h2", None)
    async with jobs(acme) as j:
        doc2 = await j.claim(did, 2)

        def count():
            return j._s.execute(text("SELECT count(*), max(document_version) FROM chunks "
                                     "WHERE tenant_id = :t AND document_id = :d"), {"t": acme, "d": did})

        assert tuple((await count()).one()) == (2, 1)                # eski sürüm hâlâ aranabilir
        assert await _complete(j, doc2, [Chunk("yeni", (), None, None)], [VEC], None, "bge-m3")
        assert tuple((await count()).one()) == (1, 2)


async def test_complete_after_delete_or_new_version_is_noop(jobs, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    _, did = await _doc(app_engine, acme)
    async with jobs(acme) as j:
        doc = await j.claim(did, 1)
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(acme) as uow:
        await uow.documents.delete(did)
    async with jobs(acme) as j:
        assert await _complete(j, doc, [Chunk("x", (), None, None)], [VEC], None, "bge-m3") is False


async def test_claimed_fail_and_existing(jobs, app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    _, did = await _doc(app_engine, acme)
    async with jobs(acme) as j:
        assert await j.claimed(did, 1) is None                    # sahiplenilmeden indekslenmez
        doc = await j.claim(did, 1)
        assert (await j.claimed(did, 1)).object_key == doc.object_key
        assert await j.claimed(did, 2) is None                    # başka sürüm
        await j.fail(did, 1, "parse_failed")
        assert await j.claimed(did, 1) is None
        assert await j.existing([did, uuid.uuid4()]) == {did: (1, "failed")}
    async with jobs(globex) as j:
        assert await j.existing([did]) == {}                      # başka kiracı görmez (RLS + filtre)
        assert await j.claimed(did, 1) is None


async def test_tenant_ids_and_idempotency_purge(app_engine, owner_engine, tenants):
    """Yalnızca onaylı kiracılar (verisi olabilecekler); başvuru bekleyen dönmez."""
    from hisar_core.db import tenant_session

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    async with tenant_session(async_sessionmaker(owner_engine), acme) as s:
        await s.execute(text("UPDATE tenants SET status = 'active' WHERE id = :t"), {"t": acme})
    ids = set(await PgTenantIds(async_sessionmaker(app_engine)).tenant_ids())
    assert acme in ids and globex not in ids
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        await s.execute(text("""INSERT INTO idempotency_keys (tenant_id, scope, key, request_hash, created_at)
                                VALUES (:t, 'test', :k, 'h', now() - interval '2 days'),
                                       (:t, 'test', :k2, 'h', now())"""),
                        {"t": acme, "k": f"eski-{uuid.uuid4().hex}", "k2": f"yeni-{uuid.uuid4().hex}"})
    async with scope(acme) as uow:                                # platform modülü (workflows/platform)
        assert await uow.idempotency.purge_expired() == 1

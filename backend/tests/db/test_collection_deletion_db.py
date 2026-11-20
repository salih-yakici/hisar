"""YT3 adım 5 — silme gerçek Postgres'te: arşivdeki koleksiyon aramada ve harness süzgecinde yok, arşivden çıkınca
döner; Silinenler'deki doküman aramada yok, geri alınınca yalnızca güncel sürümün parçaları döner; Silinenler'deyken
biten alım parçaları kapalı yazar; süre dolan doküman süpürücüyle gider (başka kurumunkine dokunmaz); dört gözün
yeni türü veritabanı kısıtından geçer."""
import json
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.knowledge.adapters.pg_jobs import PgTenantJobScope
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.domain.chunking import Chunk
from modules.knowledge.domain.search import RankList, SearchQuery
from modules.platform.adapters.pg_audit import PgAuditLog
from tests.db.test_collection_levels_db import _scope
from tests.db.test_search_index import _chunk, _collection, _Search, _vec

VEC = [0.01] * 1024


def _index(app_engine):
    return _Search(PgVectorIndexScope(async_sessionmaker(app_engine, expire_on_commit=False)))


async def _found(index, tenant, cid, chunk, i) -> bool:
    q = SearchQuery(tenant, (cid,), "x", (), 8, (RankList.VECTOR,))
    return chunk in (await index.ranked(q, _vec(i), 50)).get(RankList.VECTOR, [])


async def test_archived_collection_is_out_of_search_and_library_until_unarchived(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    chunk = await _chunk(app_engine, acme, cid, did, "arşiv içeriği", 50)
    index, library = _index(app_engine), PgLibrary(async_sessionmaker(app_engine))
    assert await _found(index, acme, cid, chunk, 50)
    async with _scope(app_engine)(acme) as uow:
        await uow.collections.set_archived(cid, "kc-sahip")
        assert (await uow.collections.get(cid)).archived_at is not None
    assert not await _found(index, acme, cid, chunk, 50)
    assert await library.visible_collections(acme, (), (cid,)) == ()
    assert (await library.collection_grants(acme, (cid,)))[0] == ()
    async with _scope(app_engine)(acme) as uow:
        await uow.collections.set_archived(cid, None)
    assert await _found(index, acme, cid, chunk, 50)
    assert await library.visible_collections(acme, (), (cid,)) == (cid,)


async def test_trash_hides_chunks_restore_brings_back_current_version_only(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    current = await _chunk(app_engine, acme, cid, did, "güncel sürüm", 51)
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:   # eski sürümün artığı (kapalı)
        await s.execute(text("""INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal,
                                                    content, acl_groups, embedding, is_active)
                                VALUES (:t, :c, :d, 0, 99, 'eski', '{}', CAST(:e AS vector), false)"""),
                        {"t": acme, "c": cid, "d": did, "e": "[" + ",".join(["0.01"] * 1024) + "]"})
    index = _index(app_engine)
    async with _scope(app_engine)(acme) as uow:
        await uow.documents.soft_delete(did, "kc-editor")
        assert await uow.documents.list(cid) == []
        assert [d.id for d in await uow.documents.trash(cid)] == [did]
        assert (await uow.collections.get(cid)).document_count == 0
    assert not await _found(index, acme, cid, current, 51)
    async with _scope(app_engine)(acme) as uow:
        await uow.documents.restore(did)
        assert (await uow.documents.get(did)).deleted_at is None
    assert await _found(index, acme, cid, current, 51)
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        active = dict((await s.execute(text("SELECT document_version, is_active FROM chunks WHERE tenant_id = :t "
                                            "AND document_id = :d"), {"t": acme, "d": did})).all())
    assert active == {1: True, 0: False}


async def test_ingest_finishing_while_in_trash_writes_inactive_chunks(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    async with _scope(app_engine)(acme) as uow:
        cid = await uow.collections.create(f"cop-{uuid.uuid4().hex[:6]}", None, ())
        did = uuid.uuid4()
        await uow.documents.create(did, cid, "s.txt", "text/plain", f"k/{did}/v1", 10, "h", None)
    jobs = PgTenantJobScope(async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)
    async with jobs(acme) as j:
        doc = await j.claim(did, 1)
    async with _scope(app_engine)(acme) as uow:
        await uow.documents.soft_delete(did, "kc-editor")
    async with jobs(acme) as j:
        locked = await j.lock_processing(doc)
        assert locked is not None and locked.active is False
        await j.index.replace(did, cid, 1, locked.acl_groups, [Chunk("silinmişken", (), None, None)], [VEC], "m",
                              active=locked.active)
        assert (await j._s.execute(text("SELECT bool_or(is_active) FROM chunks WHERE tenant_id = :t AND "
                                        "document_id = :d"), {"t": acme, "d": did})).scalar_one() is False


async def test_purge_deleted_removes_only_expired_in_own_tenant(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    _, old = await _collection(app_engine, acme)
    _, fresh = await _collection(app_engine, acme)
    _, theirs = await _collection(app_engine, globex)
    for tenant, did in ((acme, old), (acme, fresh), (globex, theirs)):
        async with _scope(app_engine)(tenant) as uow:
            await uow.documents.soft_delete(did, "kc-x")
    for tenant, did in ((acme, old), (globex, theirs)):           # süre doldu (40 gün önce silinmiş gibi)
        async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
            await s.execute(text("UPDATE documents SET deleted_at = now() - interval '40 days' "
                                 "WHERE tenant_id = :t AND id = :i"), {"t": tenant, "i": did})
    jobs = PgTenantJobScope(async_sessionmaker(app_engine, expire_on_commit=False), PgAuditLog)
    async with jobs(acme) as j:
        assert await j.purge_deleted(30) == 1
        assert set(await j.existing([old, fresh])) == {fresh}
    async with jobs(globex) as j:
        assert set(await j.existing([theirs])) == {theirs}       # başka kurumun süpürmesi kendi turunda


async def test_resource_delete_kind_passes_the_check_constraint(app_engine, tenants):
    """Göç 0105: `change_requests.kind` += resource_delete (istek kaydı; bildirim işi kuyruk olmadan atlanır)."""
    acme = tenants["acme"]["tenant"]
    target = str(uuid.uuid4())
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        await s.execute(text("""
            INSERT INTO change_requests (tenant_id, kind, target, target_label, payload, fingerprint, requested_by,
                                         expires_at)
            VALUES (:t, 'resource_delete', :g, 'Arşivlik', CAST(:p AS jsonb), 'parmak-izi', 'kc-kurul',
                    now() + interval '7 days')"""),
                        {"t": acme, "g": target, "p": json.dumps({"resource": "collection", "id": target})})
        kind = (await s.execute(text("SELECT kind FROM change_requests WHERE tenant_id = :t AND target = :g"),
                                {"t": acme, "g": target})).scalar_one()
    assert kind == "resource_delete"

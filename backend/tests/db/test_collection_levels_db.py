"""YT3 adım 4 — koleksiyon kademeleri gerçek Postgres'te: parça ACL'i kademelerin birleşimi (tek yazar), arama ve
harness'in koleksiyon süzgeci görür / düzenler / siler grubunu da kullanır sayar, alt grup üyesi (etkin gruplar)
üst gruba açık koleksiyonda arar, başka kiracı ve grup dışı görmez."""
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.db import tenant_session
from hisar_core.resource_access import effective_groups
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.domain.search import RankList, SearchQuery
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from tests.db.test_search_index import DEFAULTS, _chunk, _collection, _Search, _vec


def _scope(app_engine):
    return PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals,
                         idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables,
                         connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)


async def _acl(app_engine, tenant_id, cid) -> set[tuple[str, ...]]:
    async with tenant_session(async_sessionmaker(app_engine), tenant_id) as s:
        rows = await s.execute(text("SELECT DISTINCT acl_groups FROM chunks WHERE tenant_id = :t AND collection_id = :c"),
                               {"t": tenant_id, "c": cid})
        return {tuple(r[0]) for r in rows}


async def test_levels_union_is_chunk_acl_and_search_filter(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid, did = await _collection(app_engine, acme, ("finans",))
    chunk = await _chunk(app_engine, acme, cid, did, "bütçe onay tablosu", 40, acl=("finans",))
    async with _scope(app_engine)(acme) as uow:
        c = await uow.collections.get(cid)
        await uow.collections.update(cid, c.name, None, c.allowed_groups, view=("denetim",),
                                     edit=("finans/yonetim",), delete=())
        got = await uow.collections.get(cid)
    assert (got.view_groups, got.edit_groups, got.delete_groups) == (("denetim",), ("finans/yonetim",), ())
    assert await _acl(app_engine, acme, cid) == {("finans", "denetim", "finans/yonetim")}   # tek yazar, birleşim

    index = _Search(PgVectorIndexScope(async_sessionmaker(app_engine, expire_on_commit=False)))

    async def found(tenant, groups) -> bool:
        q = SearchQuery(tenant, (cid,), "bütçe", tuple(groups), 8, (RankList.VECTOR,))
        return chunk in (await index.ranked(q, _vec(40), 50)).get(RankList.VECTOR, [])

    assert await found(acme, ("denetim",))                                   # görür grubu kullanır da
    assert await found(acme, effective_groups(["finans/muhasebe"]))          # alt grup üyesi (etkin gruplar)
    assert not await found(acme, ("satis",))                                 # grup dışı
    assert not await found(acme, ())
    assert not await found(globex, ("finans",))                              # başka kiracı

    library = PgLibrary(async_sessionmaker(app_engine))
    assert await library.visible_collections(acme, ("denetim",), (cid,)) == (cid,)
    assert await library.visible_collections(acme, ("satis",), (cid,)) == ()
    granted, groups = await library.collection_grants(acme, (cid,))
    assert granted == (cid,) and set(groups) == {"finans", "denetim", "finans/yonetim"}


async def test_levels_unchanged_when_omitted_and_open_collection_stays_open(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    async with _scope(app_engine)(acme) as uow:
        cid = await uow.collections.create(f"acik-{uuid.uuid4().hex[:6]}", None, (), view=("ik",))
        await uow.collections.update(cid, "yeni", None, ())                  # kademe verilmedi → değişmez
        c = await uow.collections.get(cid)
    assert c.view_groups == ("ik",) and c.allowed_groups == ()
    async with _scope(app_engine)(acme) as uow:
        did = uuid.uuid4()
        await uow.documents.create(did, cid, "a.md", "text/markdown", f"k/{did}", 1, "h", None)
    chunk = await _chunk(app_engine, acme, cid, did, "açık koleksiyon", 41)
    async with _scope(app_engine)(acme) as uow:
        await uow.collections.update(cid, "yeni", None, (), view=("ik", "hukuk"))
    assert await _acl(app_engine, acme, cid) == {()}                          # kullanır boş: herkes (ACL boş)
    index = _Search(PgVectorIndexScope(async_sessionmaker(app_engine, expire_on_commit=False)))
    q = SearchQuery(acme, (cid,), "açık", (), 8, (RankList.VECTOR,))
    assert chunk in (await index.ranked(q, _vec(41), 50))[RankList.VECTOR]

"""rag-service SQL'i gerçek Postgres'te: kiracı, koleksiyon, sürüm ve iki ACL süzgeci; köksüz liste."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.adapters.pg_vector_index import PgVectorIndexScope
from modules.knowledge.domain.search import ALL_LISTS, RankList, SearchQuery
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables

DEFAULTS = load_defaults(get_settings().limits_file)


def _vec(i: int) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    return v


def _lit(v: list[float]) -> str:
    return "[" + ",".join(str(x) for x in v) + "]"


async def _collection(app_engine, tenant_id, groups=()):
    scope = PgTenantScope(async_sessionmaker(app_engine), DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(tenant_id) as uow:
        cid = await uow.collections.create(f"arama-{uuid.uuid4().hex[:6]}", None, groups)
        did = uuid.uuid4()
        await uow.documents.create(did, cid, f"{uuid.uuid4().hex[:6]}.md", "text/markdown", f"k/{did}", 1, "h", None)
    return cid, did


async def _chunk(app_engine, tenant_id, cid, did, content, vec_i, acl=(), active=True, ordinal=None):
    async with tenant_session(async_sessionmaker(app_engine), tenant_id) as s:
        row = await s.execute(text("""
            INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, content,
                                heading_path, page_from, acl_groups, embedding, is_active)
            VALUES (:t, :c, :d, 1, :o, :content, ARRAY['Madde 1'], 3, :acl, CAST(:e AS vector), :active)
            RETURNING id"""), {"t": tenant_id, "c": cid, "d": did, "o": ordinal or vec_i, "content": content,
                               "acl": list(acl), "e": _lit(_vec(vec_i)), "active": active})
        return row.scalar_one()


class _Search:
    """Arama yüzü: her çağrı kiracının kendi transaction'ında (`PgVectorIndexScope`)."""

    def __init__(self, scope):
        self._scope = scope

    async def ranked(self, query, vector, per_list):
        async with self._scope(query.tenant_id) as ix:
            return await ix.ranked(query, vector, per_list)

    async def load(self, query, ids):
        async with self._scope(query.tenant_id) as ix:
            return await ix.load(query, ids)


@pytest.fixture
def index(app_engine):
    return _Search(PgVectorIndexScope(async_sessionmaker(app_engine, expire_on_commit=False)))


def _q(tenant, cids, text_, groups=(), lists=ALL_LISTS):
    return SearchQuery(tenant, tuple(cids), text_, tuple(groups), 8, lists)


async def test_simple_prefix_list_catches_what_turkish_stemmer_misses(index, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    izin = await _chunk(app_engine, acme, cid, did, "Çalışanın yıllık izinleri on dört gündür.", 1)
    await _chunk(app_engine, acme, cid, did, "Fazla mesai ücreti yüzde elli zamlı ödenir.", 2)
    ranked = await index.ranked(_q(acme, [cid], "izin"), None, 50)
    assert ranked[RankList.TURKISH] == []                 # "izin" → iz, "izinleri" → izin (docs/06)
    assert ranked[RankList.SIMPLE] == [izin]              # 'izin':* önek eşleşmesi


async def test_short_words_do_not_match_everything(index, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    await _chunk(app_engine, acme, cid, did, "on iki ay", 3)
    ranked = await index.ranked(_q(acme, [cid], "o ne", lists=(RankList.SIMPLE,)), None, 50)
    assert ranked[RankList.SIMPLE] == []


async def test_vector_list_orders_by_cosine(index, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    near = await _chunk(app_engine, acme, cid, did, "yakın", 5)
    far = await _chunk(app_engine, acme, cid, did, "uzak", 6)
    q = _vec(5)
    q[6] = 0.3
    ranked = await index.ranked(_q(acme, [cid], "x", lists=(RankList.VECTOR,)), q, 50)
    assert ranked[RankList.VECTOR] == [near, far]


async def test_filters_tenant_collection_version_and_acl(index, app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    other_cid, other_did = await _collection(app_engine, acme)
    hukuk_cid, hukuk_did = await _collection(app_engine, acme, ("hukuk",))
    g_cid, g_did = await _collection(app_engine, globex)

    visible = await _chunk(app_engine, acme, cid, did, "gizlilik sözleşmesi feshi", 10)
    await _chunk(app_engine, acme, cid, did, "gizlilik sözleşmesi eski sürüm", 11, active=False)
    await _chunk(app_engine, acme, cid, did, "gizlilik sözleşmesi ik grubuna özel", 12, acl=("ik",))
    await _chunk(app_engine, acme, other_cid, other_did, "gizlilik sözleşmesi başka koleksiyon", 13)
    hukuk = await _chunk(app_engine, acme, hukuk_cid, hukuk_did, "gizlilik sözleşmesi hukuk", 14, acl=("hukuk",))
    await _chunk(app_engine, globex, g_cid, g_did, "gizlilik sözleşmesi globex", 15)

    def ids(r):
        return {i for lst in r.values() for i in lst}

    vec = _vec(10)
    got = ids(await index.ranked(_q(acme, [cid, hukuk_cid, g_cid], "gizlilik sözleşmesi"), vec, 50))
    assert got == {visible}                                       # grupsuz kullanıcı
    got = ids(await index.ranked(_q(acme, [cid, hukuk_cid], "gizlilik sözleşmesi", ("hukuk",)), vec, 50))
    assert got == {visible, hukuk}
    # Başka kiracının koleksiyon kimliğini bilmek yetmez
    assert ids(await index.ranked(_q(acme, [g_cid], "gizlilik", ()), vec, 50)) == set()
    loaded = await index.load(_q(acme, [cid], "x"), [visible, hukuk])
    assert set(loaded) == {visible}                               # load da aynı süzgeçten geçer
    hit = loaded[visible]
    assert hit.heading_path == ("Madde 1",) and hit.page_from == 3 and hit.filename.endswith(".md")


async def test_collection_acl_applies_even_if_chunk_acl_is_stale(index, app_engine, tenants):
    """Koleksiyon gruplu ama parçanın acl_groups'u boş kalmış (yarım güncelleme): yine görünmez."""
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme, ("finans",))
    await _chunk(app_engine, acme, cid, did, "bütçe tablosu", 20, acl=())
    r = await index.ranked(_q(acme, [cid], "bütçe"), _vec(20), 50)
    assert all(v == [] for v in r.values())


async def test_stopword_only_query_is_safe(index, app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    await _chunk(app_engine, acme, cid, did, "ve ile ama", 30)
    r = await index.ranked(_q(acme, [cid], "ve", lists=(RankList.TURKISH,)), None, 50)
    assert r[RankList.TURKISH] == []

"""knowledge `Library` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness (belge araçları, API anahtarı yetkisi) şuna dayanır:
- koleksiyon ACL'i: boş grup listesi herkese açık, yoksa çağıranın gruplarından biri gerekir; istenen kimliklerden
  kiracıda olmayanlar sessizce düşer;
- `collection_grants` ACL'e bakmaz (asistana bağlı koleksiyon yetkidir), yalnızca kiracıda var olanları ve
  gruplarının birleşimini verir;
- yalnızca hazır (`ready`) doküman listelenir ve okunur; okumada parça ACL'i ve sayfa aralığı uygulanır, etkin
  olmayan parça görünmez; okunacak parça yoksa None;
- soru önerisi pasajı (`sample_passages`, evaluation): uygun düz metin varsa yalnızca o; hiç yoksa tablo, dipnotlu
  metin ve kısa parça, uzunlar önce (SOS);
- başka kiracının koleksiyonu ve dokümanı görünmez.
"""
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.db import tenant_session
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.knowledge.contract import Library
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from tests.contracts.knowledge.fakes import FakeLibrary, _Chunk, _Collection, _Document
from tests.db.test_search_index import DEFAULTS, _chunk, _collection


@pytest.fixture(params=["sahte", "postgres"])
async def world(request, app_engine, tenants):
    """acme: açık koleksiyon (hazır doküman: açık parça, "hukuk" parçası, etkin olmayan parça; bir de hazır olmayan
    doküman) ve "ik" gruplu koleksiyon; globex: açık koleksiyon. Bütün parçalar sayfa 3.
    → (kütüphane, acme, globex, kimlikler)"""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        lib = FakeLibrary()
        ids = {k: uuid4() for k in ("open", "ik", "g", "doc", "pending")}
        lib.collections = {ids["open"]: _Collection(acme, "arama-a"), ids["ik"]: _Collection(acme, "arama-b", ("ik",)),
                           ids["g"]: _Collection(globex, "arama-c")}
        lib.documents = {ids["doc"]: _Document(acme, ids["open"], "a.md", 9),
                         ids["pending"]: _Document(acme, ids["open"], "b.md", None, ready=False)}
        lib.chunks = [_Chunk(ids["doc"], 0, "birinci bölüm", ("Madde 1",), 3),
                      _Chunk(ids["doc"], 1, "gizli bölüm", ("Madde 1",), 3, acl=("hukuk",)),
                      _Chunk(ids["doc"], 2, "eski bölüm", ("Madde 1",), 3, active=False)]
        yield lib, acme, globex, ids
        return
    open_c, doc = await _collection(app_engine, acme)
    ik_c, _ = await _collection(app_engine, acme, ("ik",))
    g_c, _ = await _collection(app_engine, globex)
    await _chunk(app_engine, acme, open_c, doc, "birinci bölüm", 40, ordinal=1)
    await _chunk(app_engine, acme, open_c, doc, "gizli bölüm", 41, acl=("hukuk",), ordinal=2)
    await _chunk(app_engine, acme, open_c, doc, "eski bölüm", 42, active=False, ordinal=3)
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    pending = uuid4()
    scope = PgTenantScope(sessions, DEFAULTS, audit=PgAuditLog, approvals=PgApprovals, idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables)
    async with scope(acme) as uow:                              # kuyrukta kalan (hazır olmayan) doküman
        await uow.documents.create(pending, open_c, "zz-bekleyen.md", "text/markdown", f"k/{pending}", 1, "h", None)
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("UPDATE documents SET status = 'ready', page_count = 9 WHERE tenant_id = :t AND id = :d"),
                        {"t": acme, "d": doc})
    yield PgLibrary(sessions), acme, globex, {"open": open_c, "ik": ik_c, "g": g_c, "doc": doc, "pending": pending}


async def test_visible_collections_respect_groups_tenant_and_request(world):
    lib, acme, _globex, ids = world
    library: Library = lib
    no_groups = await library.visible_collections(acme, (), None)
    assert ids["open"] in no_groups and ids["ik"] not in no_groups and ids["g"] not in no_groups
    assert ids["ik"] in await library.visible_collections(acme, ("ik",), None)
    assert await library.visible_collections(acme, ("ik",), (ids["ik"], ids["g"])) == (ids["ik"],)
    assert await library.visible_collections(acme, (), (ids["ik"],)) == ()


async def test_grants_and_names_ignore_acl_but_not_tenant(world):
    lib, acme, _globex, ids = world
    assert await lib.collection_grants(acme, (ids["ik"], ids["g"])) == ((ids["ik"],), ("ik",))
    assert await lib.collection_grants(acme, ()) == ((), ())
    names = await lib.collection_names(acme, (ids["open"], ids["ik"], ids["g"]))
    assert len(names) == 2 and list(names) == sorted(names)
    assert await lib.collection_names(acme, ()) == ()


async def test_list_only_ready_documents(world):
    lib, acme, globex, ids = world
    docs = await lib.list_documents(acme, (ids["open"],))
    assert [(d.id, d.page_count, d.chunk_count) for d in docs] == [(ids["doc"], 9, 2)]   # etkin parçalar
    assert await lib.list_documents(acme, ()) == []
    assert await lib.list_documents(globex, (ids["open"],)) == []


async def test_read_applies_chunk_acl_pages_and_tenant(world):
    lib, acme, globex, ids = world
    cols = (ids["open"],)
    doc = await lib.read_document(acme, cols, (), ids["doc"], None, None)
    assert doc.sections == ((("Madde 1",), 3, "birinci bölüm"),) and doc.info.chunk_count == 1
    assert [c for _, _, c in (await lib.read_document(acme, cols, ("hukuk",), ids["doc"], None, None)).sections] \
        == ["birinci bölüm", "gizli bölüm"]
    assert (await lib.read_document(acme, cols, (), ids["doc"], 3, 3)) is not None
    assert await lib.read_document(acme, cols, (), ids["doc"], 4, 9) is None             # sayfa 3 aralık dışında
    assert await lib.read_document(acme, cols, (), ids["pending"], None, None) is None    # hazır değil
    assert await lib.read_document(acme, (ids["ik"],), (), ids["doc"], None, None) is None  # koleksiyon dışı
    assert await lib.read_document(acme, (), (), ids["doc"], None, None) is None
    assert await lib.read_document(globex, cols, (), ids["doc"], None, None) is None     # çapraz kiracı


async def test_sample_passages_ready_active_long_enough_and_tenant_only(world):
    """H19: değerlendirme sorusu önerisi — grup süzgeci yok (owner/admin işlemi), kiracı ve hazırlık süzgeci var."""
    lib, acme, globex, ids = world
    got = await lib.sample_passages(acme, (ids["open"],), 1, 10)
    assert sorted(p.content for p in got) == ["birinci bölüm", "gizli bölüm"]             # etkin olmayan yok
    assert {p.document_id for p in got} == {ids["doc"]} and {p.heading_path for p in got} == {("Madde 1",)}
    assert [p.content for p in await lib.sample_passages(acme, (ids["open"],), 12, 10)] == ["birinci bölüm"]
    assert len(await lib.sample_passages(acme, (ids["open"],), 1, 1)) == 1
    assert await lib.sample_passages(acme, (), 1, 10) == []
    assert await lib.sample_passages(globex, (ids["open"],), 1, 10) == []               # çapraz kiracı


@pytest.fixture(params=["sahte", "postgres"])
async def shelf(request, app_engine, tenants):
    """→ (kütüphane, acme, globex, koy). `koy(kiracı, {içerik: etkin mi}, ready=)` tek dokümanlı yeni koleksiyon
    açar, kimliğini döner."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        lib = FakeLibrary()

        async def put_fake(tenant, chunks, ready=True):
            cid, did = uuid4(), uuid4()
            lib.collections[cid] = _Collection(tenant, f"raf-{cid.hex[:6]}")
            lib.documents[did] = _Document(tenant, cid, "raf.md", ready=ready)
            lib.chunks += [_Chunk(did, i, content, active=active)
                           for i, (content, active) in enumerate(chunks.items(), 1)]
            return cid

        return lib, acme, globex, put_fake
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)

    async def put_postgres(tenant, chunks, ready=True):
        cid, did = await _collection(app_engine, tenant)
        for i, (content, active) in enumerate(chunks.items(), 1):
            await _chunk(app_engine, tenant, cid, did, content, i, active=active)
        if ready:
            async with tenant_session(sessions, tenant) as s:
                await s.execute(text("UPDATE documents SET status = 'ready' WHERE tenant_id = :t AND id = :d"),
                                {"t": tenant, "d": did})
        return cid

    return PgLibrary(sessions), acme, globex, put_postgres


TABLE = "| Kıdem | İzin |\n| --- | --- |\n| 1-5 yıl | 14 gün |\n| 5-15 yıl | 20 gün |"
FOOTNOTED = "Dipnot: 2 Deneme süresi hariçtir.\n\nYıllık izin, işe girişten bir yıl sonra kullanılır."
PLAIN = "Fazla mesai ücreti yüzde elli zamlı ödenir ve ertesi ayın bordrosuna yansır."
MIN_CHARS = 60


async def test_sample_passages_fall_back_to_tables_footnotes_and_short_text(shelf):
    """SOS Kabul 1: uygun düz metin hiç yoksa ötekiler döner; `min_chars` o zaman tercih sınırıdır."""
    lib, acme, _globex, put = shelf
    cols = (await put(acme, {"Kısa.": True, TABLE: True, "Biraz uzun satır.": True, FOOTNOTED: True}),)
    got = [p.content for p in await lib.sample_passages(acme, cols, MIN_CHARS, 10)]
    assert set(got[:2]) == {TABLE, FOOTNOTED}                         # sınırı karşılayanlar önce (kendi içinde rastgele)
    assert got[2:] == ["Biraz uzun satır.", "Kısa."]                  # kısalar uzundan kısaya
    assert [p.content for p in await lib.sample_passages(acme, cols, MIN_CHARS, 1)][0] in {TABLE, FOOTNOTED}


async def test_sample_passages_use_only_plain_text_when_there_is_any(shelf):
    """SOS Kabul 2: bir tane bile uygun düz metin varsa tablo, dipnotlu metin ve kısa parça gelmez."""
    lib, acme, _globex, put = shelf
    tables = await put(acme, {TABLE: True, FOOTNOTED: True, "Kısa.": True})
    mixed = await put(acme, {TABLE + "\n| 15+ yıl | 26 gün |": True, PLAIN: True})
    assert [p.content for p in await lib.sample_passages(acme, (tables, mixed), MIN_CHARS, 10)] == [PLAIN]


async def test_sample_passages_fallback_keeps_active_ready_and_tenant_filters(shelf):
    """Yalnızca tablolu koleksiyonlar: süzgeçler yedek yolda da aynı (kayıt §2 teslim notu 5)."""
    lib, acme, globex, put = shelf
    mine = await put(acme, {TABLE: True, TABLE + "\n| eski | sürüm |": False})
    pending = await put(acme, {TABLE + "\n| hazır | değil |": True}, ready=False)
    theirs = await put(globex, {TABLE + "\n| başka | kurum |": True})
    every = (mine, pending, theirs)
    assert [p.content for p in await lib.sample_passages(acme, every, MIN_CHARS, 10)] == [TABLE]
    assert [p.content for p in await lib.sample_passages(globex, every, MIN_CHARS, 10)] \
        == [TABLE + "\n| başka | kurum |"]
    assert await lib.sample_passages(globex, (mine,), MIN_CHARS, 10) == []
    assert await lib.sample_passages(acme, (pending,), MIN_CHARS, 10) == []


async def test_sample_passages_inactive_or_unready_plain_text_does_not_block_the_fallback(shelf):
    """Etkin olmayan, hazır olmayan ya da başka kiracıya ait düz metin "uygun düz metin" sayılmaz."""
    lib, acme, globex, put = shelf
    cols = (await put(acme, {TABLE: True, PLAIN: False}), await put(acme, {PLAIN: True}, ready=False),
            await put(globex, {PLAIN: True}))
    assert [p.content for p in await lib.sample_passages(acme, cols, MIN_CHARS, 10)] == [TABLE]

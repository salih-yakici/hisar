"""agent-service DocumentLibrary SQL'i gerçek Postgres'te: kiracı, koleksiyon ACL'i, parça ACL'i, sayfa."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from agent_service.adapters.library_db import DbDocumentLibrary
from hisar_core.db import tenant_session

from .test_search_index import _chunk, _collection


@pytest.fixture
def library(app_engine):
    return DbDocumentLibrary(async_sessionmaker(app_engine, expire_on_commit=False))


async def _ready(app_engine, tenant, did):
    async with tenant_session(async_sessionmaker(app_engine), tenant) as s:
        await s.execute(text("UPDATE documents SET status = 'ready', page_count = 9 WHERE tenant_id = :t AND id = :d"),
                        {"t": tenant, "d": did})


async def test_visible_collections_respect_groups_tenant_and_request(library, app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    open_c, _ = await _collection(app_engine, acme)
    ik_c, _ = await _collection(app_engine, acme, ("ik",))
    g_c, _ = await _collection(app_engine, globex)
    no_groups = await library.visible_collections(acme, (), None)
    assert open_c in no_groups and ik_c not in no_groups and g_c not in no_groups
    assert ik_c in await library.visible_collections(acme, ("ik",), None)
    assert await library.visible_collections(acme, ("ik",), (ik_c, g_c)) == (ik_c,)   # yabancı kimlik düşer
    assert await library.visible_collections(acme, (), (ik_c,)) == ()


async def test_list_and_read_only_ready_visible_documents(library, app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    await _chunk(app_engine, acme, cid, did, "birinci bölüm", 40, ordinal=0)
    await _chunk(app_engine, acme, cid, did, "gizli bölüm", 41, acl=("hukuk",), ordinal=1)
    assert await library.list_documents(acme, (cid,)) == []                 # henüz ready değil
    await _ready(app_engine, acme, did)
    docs = await library.list_documents(acme, (cid,))
    assert [d.id for d in docs] == [did] and docs[0].page_count == 9

    doc = await library.read_document(acme, (cid,), (), did, None, None)
    assert [content for _, _, content in doc.sections] == ["birinci bölüm"]  # parça ACL'i
    doc = await library.read_document(acme, (cid,), ("hukuk",), did, None, None)
    assert len(doc.sections) == 2
    assert await library.read_document(acme, (cid,), (), did, 4, 9) is None  # sayfa 3 aralık dışında
    assert await library.read_document(acme, (uuid.uuid4(),), (), did, None, None) is None
    assert await library.read_document(globex, (cid,), (), did, None, None) is None   # çapraz kiracı


async def test_assistant_store_and_grants(app_engine, tenants):
    from agent_service.adapters.assistant_store_db import DbAssistantStore

    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store, library = DbAssistantStore(sessions), DbDocumentLibrary(sessions)
    stored = await store.get(acme["tenant"], "dokuman")                     # conftest tohumu
    assert stored.collection_ids == (acme["collection"],)
    assert await store.get(globex["tenant"], "yok") is None
    ik_c, _ = await _collection(app_engine, acme["tenant"], ("ik",))
    ids, groups = await library.collection_grants(acme["tenant"], (ik_c, globex["collection"]))
    assert ids == (ik_c,) and groups == ("ik",)                              # yabancı koleksiyon düşer


async def test_portal_document_sections_respect_tenant_and_chunk_acl(app_engine, tenants):
    """Portal doküman okuma görünümü (GET /documents/{id}/content) SQL'i."""
    from portal_api.repositories.documents import PgDocumentRepository

    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    await _chunk(app_engine, acme, cid, did, "birinci bölüm", 50, ordinal=1)
    await _chunk(app_engine, acme, cid, did, "gizli bölüm", 51, acl=("hukuk",), ordinal=2)
    sessions = async_sessionmaker(app_engine)
    async with tenant_session(sessions, acme) as s:
        repo = PgDocumentRepository(s, acme)
        assert [x.content for x in await repo.sections(did, None, 10)] == ["birinci bölüm", "gizli bölüm"]
        assert [x.content for x in await repo.sections(did, (), 10)] == ["birinci bölüm"]
        assert len(await repo.sections(did, ("hukuk",), 10)) == 2
        assert len(await repo.sections(did, None, 1)) == 1
    async with tenant_session(sessions, globex) as s:
        assert await PgDocumentRepository(s, globex).sections(did, None, 10) == []   # çapraz kiracı

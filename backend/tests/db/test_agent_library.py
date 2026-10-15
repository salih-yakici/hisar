"""Portal doküman okuma görünümü SQL'i gerçek Postgres'te: kiracı ve parça ACL'i. agent-service okuyucusu (`Library`)
sözleşme testinde: tests/contracts/knowledge/test_library.py."""
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session

from .test_search_index import _chunk, _collection


async def test_portal_document_sections_respect_tenant_and_chunk_acl(app_engine, tenants):
    """Portal doküman okuma görünümü (GET /documents/{id}/content) SQL'i."""
    from modules.knowledge.adapters.pg_documents import PgDocumentRepository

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

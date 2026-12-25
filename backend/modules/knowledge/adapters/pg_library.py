"""DocumentLibrary'nin Postgres uygulaması: tenant_session (RLS) + her sorguda açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.resource_access import Grants, use_groups
from modules.knowledge.contract import DocumentInfo, DocumentText, Passage

# Kullanır listesi boşsa herkes; doluysa kullanır ∪ görür ∪ düzenler ∪ siler (YT3 kademe kuralı, parça ACL'iyle aynı)
_COLLECTION_ACL = ("(cardinality(c.allowed_groups) = 0 OR (c.allowed_groups || c.view_groups || c.edit_groups "
                   "|| c.delete_groups) && CAST(:groups AS text[]))")

_VISIBLE = text(f"""
    SELECT c.id FROM collections c
     WHERE c.tenant_id = :t AND c.archived_at IS NULL AND {_COLLECTION_ACL}
       AND (CAST(:requested AS uuid[]) IS NULL OR c.id = ANY(CAST(:requested AS uuid[])))
     ORDER BY c.name
""")

_GRANTS = text("""
    SELECT c.id, c.allowed_groups, c.view_groups, c.edit_groups, c.delete_groups FROM collections c
     WHERE c.tenant_id = :t AND c.id = ANY(CAST(:ids AS uuid[])) AND c.archived_at IS NULL
     ORDER BY c.name
""")

_LIST = text("""
    SELECT d.id, d.collection_id, d.filename, d.page_count,
           (SELECT count(*) FROM chunks ch WHERE ch.tenant_id = d.tenant_id AND ch.document_id = d.id
                                             AND ch.is_active) AS chunk_count
      FROM documents d
     WHERE d.tenant_id = :t AND d.collection_id = ANY(:cids) AND d.status = 'ready' AND d.deleted_at IS NULL
     ORDER BY d.filename
     LIMIT 200
""")

_DOC = text("""
    SELECT d.id, d.collection_id, d.filename, d.page_count FROM documents d
     WHERE d.tenant_id = :t AND d.id = :id AND d.collection_id = ANY(:cids) AND d.status = 'ready'
       AND d.deleted_at IS NULL
""")

_CHUNKS = text("""
    SELECT ch.heading_path, ch.page_from, ch.content FROM chunks ch
     WHERE ch.tenant_id = :t AND ch.document_id = :id AND ch.is_active
       AND (cardinality(ch.acl_groups) = 0 OR ch.acl_groups && CAST(:groups AS text[]))
       AND (CAST(:pf AS int) IS NULL OR coalesce(ch.page_to, ch.page_from) >= :pf)
       AND (CAST(:pt AS int) IS NULL OR ch.page_from <= :pt)
     ORDER BY ch.ordinal
     LIMIT 400
""")


# `tier = 1`: uygun düz metin varsa yalnızca o satırlar, hiç yoksa hepsi (tablo, dipnotlu metin, kısa parça).
# Sıra: `:m` sınırını karşılayanlar (NULL) rastgele önce, kısalar uzundan kısaya.
_SAMPLE = text("""
    SELECT p.document_id, p.filename, p.heading_path, p.content FROM (
        SELECT ch.document_id, d.filename, ch.heading_path, ch.content,
               rank() OVER (ORDER BY (char_length(ch.content) >= :m AND ch.content NOT LIKE '| %'
                                      AND ch.content NOT LIKE 'Dipnot: %') DESC) AS tier
          FROM chunks ch
          JOIN documents d ON d.tenant_id = ch.tenant_id AND d.id = ch.document_id AND d.status = 'ready'
         WHERE ch.tenant_id = :t AND ch.collection_id = ANY(:c) AND ch.is_active) p
     WHERE p.tier = 1
     ORDER BY CASE WHEN char_length(p.content) < :m THEN char_length(p.content) END DESC NULLS FIRST, random()
     LIMIT :n
""")

_NAMES = text("SELECT name FROM collections WHERE tenant_id = :t AND id = ANY(:ids) ORDER BY name")


class PgLibrary:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_VISIBLE, {"t": tenant_id, "groups": list(groups),
                                              "requested": None if requested is None else list(requested)})
            return tuple(r.id for r in rows)

    async def collection_grants(self, tenant_id: UUID,
                                collection_ids: tuple[UUID, ...]) -> tuple[tuple[UUID, ...], tuple[str, ...]]:
        if not collection_ids:
            return (), ()
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = (await s.execute(_GRANTS, {"t": tenant_id, "ids": list(collection_ids)})).all()
        return tuple(r.id for r in rows), tuple(dict.fromkeys(
            g for r in rows for g in use_groups(Grants(tuple(r.allowed_groups), tuple(r.view_groups),
                                                       tuple(r.edit_groups), tuple(r.delete_groups)))))

    async def collection_names(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> tuple[str, ...]:
        if not collection_ids:
            return ()
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_NAMES, {"t": tenant_id, "ids": list(collection_ids)})
            return tuple(r.name for r in rows)

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]:
        if not collection_ids:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_LIST, {"t": tenant_id, "cids": list(collection_ids)})
            return [DocumentInfo(r.id, r.collection_id, r.filename, r.page_count, r.chunk_count) for r in rows]

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        if not collection_ids:
            return None
        async with tenant_session(self._sessions, tenant_id) as s:
            doc = (await s.execute(_DOC, {"t": tenant_id, "id": document_id, "cids": list(collection_ids)})).first()
            if doc is None:
                return None
            rows = await s.execute(_CHUNKS, {"t": tenant_id, "id": document_id, "groups": list(groups),
                                             "pf": page_from, "pt": page_to})
            sections = tuple((tuple(r.heading_path or ()), r.page_from, r.content) for r in rows)
        if not sections:
            return None
        return DocumentText(DocumentInfo(doc.id, doc.collection_id, doc.filename, doc.page_count, len(sections)),
                            sections)

    async def sample_passages(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], min_chars: int,
                              limit: int) -> list[Passage]:
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_SAMPLE, {"t": tenant_id, "c": list(collection_ids), "m": min_chars, "n": limit})
        return [Passage(r.document_id, r.filename, tuple(r.heading_path or ()), r.content) for r in rows]

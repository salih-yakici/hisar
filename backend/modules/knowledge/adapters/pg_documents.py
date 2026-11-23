from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.errors import AppError
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex
from modules.knowledge.contract import Document, DocumentSection, DocumentStatus

_SELECT = """
    SELECT d.id, d.tenant_id, d.collection_id, d.filename, d.mime_type, d.object_key, d.size_bytes, d.sha256,
           d.version, d.status, d.error, d.page_count, d.created_at, d.updated_at, d.deleted_at,
           (SELECT count(*) FROM chunks k WHERE k.tenant_id = d.tenant_id AND k.document_id = d.id
              AND k.document_version = d.version) AS chunk_count
      FROM documents d
     WHERE d.tenant_id = :t {where}
"""


def _document(r: Row[Any]) -> Document:
    return Document(r.id, r.tenant_id, r.collection_id, r.filename, r.mime_type, r.object_key, r.size_bytes,
                    r.sha256, r.version, DocumentStatus(r.status), r.error, r.page_count, r.chunk_count,
                    r.created_at, r.updated_at, r.deleted_at)


class PgDocumentRepository:
    """RLS + her sorguda açık tenant_id (ANAYASA §7.1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self, collection_id: UUID) -> list[Document]:
        """Silinenler hariç."""
        rows = await self._s.execute(text(_SELECT.format(where="AND d.collection_id = :c AND d.deleted_at IS NULL")
                                          + " ORDER BY d.created_at"), {"t": self._t, "c": collection_id})
        return [_document(r) for r in rows]

    async def trash(self, collection_id: UUID) -> list[Document]:
        """Silinenler, en yeni silinen önce."""
        rows = await self._s.execute(text(_SELECT.format(where="AND d.collection_id = :c AND d.deleted_at IS NOT NULL")
                                          + " ORDER BY d.deleted_at DESC"), {"t": self._t, "c": collection_id})
        return [_document(r) for r in rows]

    async def get(self, document_id: UUID) -> Document | None:
        row = (await self._s.execute(text(_SELECT.format(where="AND d.id = :id")),
                                     {"t": self._t, "id": document_id})).first()
        return _document(row) if row else None

    async def get_by_filename(self, collection_id: UUID, filename: str, *, lock: bool = False) -> Document | None:
        sql = _SELECT.format(where="AND d.collection_id = :c AND d.filename = :f")
        if lock:
            sql += " FOR UPDATE OF d"
        row = (await self._s.execute(text(sql), {"t": self._t, "c": collection_id, "f": filename})).first()
        return _document(row) if row else None

    async def count_in_collection(self, collection_id: UUID) -> int:
        return (await self._s.execute(
            text("SELECT count(*) FROM documents WHERE tenant_id = :t AND collection_id = :c AND deleted_at IS NULL"),
            {"t": self._t, "c": collection_id},
        )).scalar_one()

    async def create(self, document_id: UUID, collection_id: UUID, filename: str, mime_type: str, object_key: str,
                     size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None:
        try:
            async with self._s.begin_nested():
                await self._s.execute(
                    text("""INSERT INTO documents (id, tenant_id, collection_id, filename, mime_type, object_key,
                                                   size_bytes, sha256, uploaded_by)
                            VALUES (:id, :t, :c, :f, :m, :k, :s, :h, :u)"""),
                    {"id": document_id, "t": self._t, "c": collection_id, "f": filename, "m": mime_type,
                     "k": object_key, "s": size_bytes, "h": sha256, "u": uploaded_by},
                )
        except IntegrityError as exc:
            if "documents_collection_filename_key" in str(exc.orig):
                raise AppError("document_conflict", 409, "Aynı adla eşzamanlı yükleme; tekrar dene") from None
            raise

    async def new_version(self, document_id: UUID, expected_version: int, mime_type: str, object_key: str,
                          size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None:
        """Yeni sürüm: durum pending'e döner. Eski parçalar yeni sürüm ready olana kadar aranır (docs/02)."""
        result = await affected(self._s,
            text("""UPDATE documents SET version = version + 1, mime_type = :m, object_key = :k, size_bytes = :s,
                           sha256 = :h, uploaded_by = :u, status = 'pending', error = NULL, attempts = 0,
                           processing_started_at = NULL, updated_at = now()
                     WHERE tenant_id = :t AND id = :id AND version = :v"""),
            {"t": self._t, "id": document_id, "v": expected_version, "m": mime_type, "k": object_key,
             "s": size_bytes, "h": sha256, "u": uploaded_by},
        )
        if result != 1:
            raise AppError("document_conflict", 409, "Doküman bu sırada değişti; tekrar dene")

    async def soft_delete(self, document_id: UUID, actor: str) -> None:
        """Silinenler'e: parçalar aynı işlemde aramadan çıkar (VectorIndex, is_active)."""
        await self._s.execute(text("""UPDATE documents SET deleted_at = now(), deleted_by = :a, updated_at = now()
                                        WHERE tenant_id = :t AND id = :id AND deleted_at IS NULL"""),
                              {"t": self._t, "id": document_id, "a": actor})
        await PgVectorIndex(self._s, self._t).set_active(document_id, active=False)

    async def restore(self, document_id: UUID) -> None:
        """Silinenler'den geri: yalnızca güncel sürümün parçaları yeniden aranır."""
        version = (await self._s.execute(text("""
            UPDATE documents SET deleted_at = NULL, deleted_by = NULL, updated_at = now()
             WHERE tenant_id = :t AND id = :id AND deleted_at IS NOT NULL RETURNING version"""),
                                         {"t": self._t, "id": document_id})).scalar_one_or_none()
        if version is not None:
            await PgVectorIndex(self._s, self._t).set_active(document_id, active=True, version=version)

    async def delete(self, document_id: UUID) -> None:
        """Parçalar bileşik FK ON DELETE CASCADE ile aynı işlemde silinir (aramadan hemen çıkar)."""
        await self._s.execute(text("DELETE FROM documents WHERE tenant_id = :t AND id = :id"),
                              {"t": self._t, "id": document_id})

    async def sections(self, document_id: UUID, groups: tuple[str, ...] | None,
                       limit: int) -> list[DocumentSection]:
        rows = await self._s.execute(text("""
            SELECT ch.heading_path, ch.page_from, ch.page_to, ch.content FROM chunks ch
             WHERE ch.tenant_id = :t AND ch.document_id = :id AND ch.is_active
               AND (CAST(:all AS boolean) OR cardinality(ch.acl_groups) = 0
                    OR ch.acl_groups && CAST(:groups AS text[]))
             ORDER BY ch.ordinal
             LIMIT :limit
        """), {"t": self._t, "id": document_id, "all": groups is None, "groups": list(groups or ()),
               "limit": limit})
        return [DocumentSection(tuple(r.heading_path or ()), r.page_from, r.page_to, r.content) for r in rows]

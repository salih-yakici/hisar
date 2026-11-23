"""DocumentJobs'un Postgres uygulaması (knowledge tabloları): tenant_session (RLS bağlamı) + her sorguda açık
tenant_id. İş akışı transaction'ında `datasource.session()` ile de kullanılır (workflows/knowledge)."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.resource_access import Grants, use_groups
from modules.knowledge.adapters.pg_vector_index import PgVectorIndex
from modules.knowledge.ports import ClaimedDocument, LockedDocument
from modules.platform.contract import AuditLogFor


class PgDocumentJobs:
    def __init__(self, session: AsyncSession, tenant_id: UUID, audit: AuditLogFor) -> None:
        self._s, self._t, self._log = session, tenant_id, audit(session, tenant_id)   # denetim: platform sözleşmesi
        self.index = PgVectorIndex(session, tenant_id)       # parçalar aynı transaction'da (§15.6: port arkasında)

    async def claim(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        row = (await self._s.execute(text("""
            UPDATE documents d
               SET status = 'processing', attempts = d.attempts + 1, processing_started_at = now(), updated_at = now()
              FROM collections c
             WHERE d.tenant_id = :t AND d.id = :id AND d.version = :v AND d.status = 'pending'
               AND c.tenant_id = d.tenant_id AND c.id = d.collection_id
         RETURNING d.id, d.collection_id, d.filename, d.object_key, d.version, d.attempts,
                   c.allowed_groups, c.view_groups, c.edit_groups, c.delete_groups
        """), {"t": self._t, "id": document_id, "v": version})).first()
        if row is None:
            return None
        return ClaimedDocument(row.id, row.collection_id, row.filename, row.object_key, row.version,
                               _acl(row), row.attempts)

    async def claimed(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        row = (await self._s.execute(text("""
            SELECT d.id, d.collection_id, d.filename, d.object_key, d.version, d.attempts,
                   c.allowed_groups, c.view_groups, c.edit_groups, c.delete_groups
              FROM documents d
              JOIN collections c ON c.tenant_id = d.tenant_id AND c.id = d.collection_id
             WHERE d.tenant_id = :t AND d.id = :id AND d.version = :v AND d.status = 'processing'
        """), {"t": self._t, "id": document_id, "v": version})).first()
        if row is None:
            return None
        return ClaimedDocument(row.id, row.collection_id, row.filename, row.object_key, row.version,
                               _acl(row), row.attempts)

    async def lock_processing(self, doc: ClaimedDocument) -> LockedDocument | None:
        state = (await self._s.execute(text("""
            SELECT d.version, d.status, d.deleted_at, c.allowed_groups, c.view_groups, c.edit_groups, c.delete_groups
              FROM documents d
              JOIN collections c ON c.tenant_id = d.tenant_id AND c.id = d.collection_id
             WHERE d.tenant_id = :t AND d.id = :id FOR UPDATE OF d
        """), {"t": self._t, "id": doc.id})).first()
        if state is None or state.version != doc.version or state.status != "processing":
            return None
        return LockedDocument(_acl(state), state.deleted_at is None)

    async def mark_ready(self, doc: ClaimedDocument, page_count: int | None, chunk_count: int) -> None:
        await self._s.execute(text("""
            UPDATE documents SET status = 'ready', error = NULL, page_count = :p, processing_started_at = NULL,
                   updated_at = now()
             WHERE tenant_id = :t AND id = :id
        """), {"t": self._t, "id": doc.id, "p": page_count})
        await self._audit("document.indexed", doc.id, {"version": doc.version, "chunks": chunk_count,
                                                       "pages": page_count})

    async def fail(self, document_id: UUID, version: int, code: str) -> None:
        await self._s.execute(text("""
            UPDATE documents SET status = 'failed', error = :e, processing_started_at = NULL, updated_at = now()
             WHERE tenant_id = :t AND id = :id AND version = :v
        """), {"t": self._t, "id": document_id, "v": version, "e": code})
        await self._audit("document.failed", document_id, {"version": version, "code": code})

    async def existing(self, document_ids: list[UUID]) -> dict[UUID, tuple[int, str]]:
        rows = await self._s.execute(text(
            "SELECT id, version, status FROM documents WHERE tenant_id = :t AND id = ANY(:ids)"),
            {"t": self._t, "ids": document_ids})
        return {r.id: (r.version, r.status) for r in rows}

    async def purge_deleted(self, retention_days: int) -> int:
        rows = (await self._s.execute(text("""
            DELETE FROM documents
             WHERE tenant_id = :t AND deleted_at IS NOT NULL AND deleted_at < now() - make_interval(days => :d)
         RETURNING id, collection_id, version"""), {"t": self._t, "d": retention_days})).all()
        for r in rows:                     # parçalar bileşik FK CASCADE ile aynı işlemde
            await self._audit("document.purged", r.id, {"collection_id": str(r.collection_id), "version": r.version,
                                                        "reason": "retention", "retention_days": retention_days})
        return len(rows)

    async def _audit(self, action: str, document_id: UUID, detail: dict[str, Any]) -> None:
        await self._log.append(action, str(document_id), detail)


def _acl(row: Row[Any]) -> tuple[str, ...]:
    """Parça ACL'i = koleksiyonu kullanabilen grupların birleşimi (YT3 §4); kullanır boşsa boş."""
    return use_groups(Grants(tuple(row.allowed_groups), tuple(row.view_groups), tuple(row.edit_groups),
                             tuple(row.delete_groups)))


class PgTenantJobScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncGenerator[PgDocumentJobs]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgDocumentJobs(s, tenant_id, self._audit)

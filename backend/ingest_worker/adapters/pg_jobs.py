"""DocumentJobs'un Postgres uygulaması: tenant_session (RLS bağlamı) + her sorguda açık tenant_id."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.limits import Limit, LimitsService
from hisar_core.limits.pg_store import PgLimitStore
from ingest_worker.domain.chunking import Chunk
from ingest_worker.ports import ClaimedDocument, SweepCandidate


def tool_text(connection: str, title: str, description: str, context: str | None = None) -> str:
    """Aracın gömülen metni: bağlantı adı (+ kurumun bağlantı bilgisi: site, proje anahtarları) + başlık + açıklama.
    Bağlantı bilgisi soruyla sistemi eşler (ör. "SCRUM'daki hatalar" → Jira); ölçüm evals/tools."""
    where = f"{connection} ({' '.join(context.split())[:300]})" if context else connection
    return f"{where} · {title}: {description}"[:2000]


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


class PgDocumentJobs:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def claim(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        row = (await self._s.execute(text("""
            UPDATE documents d
               SET status = 'processing', attempts = d.attempts + 1, processing_started_at = now(), updated_at = now()
              FROM collections c
             WHERE d.tenant_id = :t AND d.id = :id AND d.version = :v AND d.status = 'pending'
               AND c.tenant_id = d.tenant_id AND c.id = d.collection_id
         RETURNING d.id, d.collection_id, d.filename, d.object_key, d.version, c.allowed_groups, d.attempts
        """), {"t": self._t, "id": document_id, "v": version})).first()
        if row is None:
            return None
        return ClaimedDocument(row.id, row.collection_id, row.filename, row.object_key, row.version,
                               tuple(row.allowed_groups), row.attempts)

    async def active_chunk_count(self, exclude_document: UUID) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM chunks WHERE tenant_id = :t AND is_active AND document_id <> :d"),
            {"t": self._t, "d": exclude_document})).scalar_one()

    async def complete(self, doc: ClaimedDocument, chunks: list[Chunk], embeddings: list[list[float]],
                       page_count: int | None, embedding_model: str) -> bool:
        state = (await self._s.execute(text("""
            SELECT d.version, d.status, c.allowed_groups FROM documents d
              JOIN collections c ON c.tenant_id = d.tenant_id AND c.id = d.collection_id
             WHERE d.tenant_id = :t AND d.id = :id FOR UPDATE OF d
        """), {"t": self._t, "id": doc.id})).first()
        if state is None or state.version != doc.version or state.status != "processing":
            return False
        # Eski sürüm parçaları ile yenisi aynı işlemde yer değiştirir: aramada boşluk veya karışım olmaz
        await self._s.execute(text("DELETE FROM chunks WHERE tenant_id = :t AND document_id = :d"),
                              {"t": self._t, "d": doc.id})
        await self._s.execute(text("""
            INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, content,
                                heading_path, page_from, page_to, acl_groups, embedding, embedding_model)
            VALUES (:t, :c, :d, :v, :o, :content, :hp, :pf, :pt, :acl, CAST(:e AS vector), :m)
        """), [{"t": self._t, "c": doc.collection_id, "d": doc.id, "v": doc.version, "o": i, "content": ch.content,
                "hp": list(ch.heading_path) or None, "pf": ch.page_from, "pt": ch.page_to,
                "acl": list(state.allowed_groups), "e": _vector(emb), "m": embedding_model}
               for i, (ch, emb) in enumerate(zip(chunks, embeddings, strict=True))])
        await self._s.execute(text("""
            UPDATE documents SET status = 'ready', error = NULL, page_count = :p, processing_started_at = NULL,
                   updated_at = now()
             WHERE tenant_id = :t AND id = :id
        """), {"t": self._t, "id": doc.id, "p": page_count})
        await self._audit("document.indexed", doc.id, {"version": doc.version, "chunks": len(chunks),
                                                       "pages": page_count})
        return True

    async def fail(self, doc: ClaimedDocument, code: str) -> None:
        await self._s.execute(text("""
            UPDATE documents SET status = 'failed', error = :e, processing_started_at = NULL, updated_at = now()
             WHERE tenant_id = :t AND id = :id AND version = :v
        """), {"t": self._t, "id": doc.id, "v": doc.version, "e": code})
        await self._audit("document.failed", doc.id, {"version": doc.version, "code": code})

    async def back_to_pending(self, doc: ClaimedDocument) -> None:
        await self._s.execute(text("""
            UPDATE documents SET status = 'pending', processing_started_at = NULL, updated_at = now()
             WHERE tenant_id = :t AND id = :id AND version = :v AND status = 'processing'
        """), {"t": self._t, "id": doc.id, "v": doc.version})

    async def sweep_candidates(self, stuck_after: timedelta, pending_after: timedelta) -> list[SweepCandidate]:
        rows = await self._s.execute(text("""
            SELECT id, collection_id, version, status, attempts FROM documents
             WHERE tenant_id = :t AND (
                   (status = 'processing' AND processing_started_at < now() - CAST(:stuck AS interval))
                OR (status = 'pending' AND updated_at < now() - CAST(:pending AS interval)))
        """), {"t": self._t, "stuck": stuck_after, "pending": pending_after})
        return [SweepCandidate(r.id, r.collection_id, r.version, r.status, r.attempts) for r in rows]

    async def existing(self, document_ids: list[UUID]) -> dict[UUID, tuple[int, str]]:
        rows = await self._s.execute(text(
            "SELECT id, version, status FROM documents WHERE tenant_id = :t AND id = ANY(:ids)"),
            {"t": self._t, "ids": document_ids})
        return {r.id: (r.version, r.status) for r in rows}

    async def purge_idempotency(self, older_than: timedelta) -> int:
        result = await self._s.execute(text(
            "DELETE FROM idempotency_keys WHERE tenant_id = :t AND created_at < now() - CAST(:ttl AS interval)"),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def purge_assistant_runs(self, older_than: timedelta) -> int:
        """Asistan koşu özetleri (ADR-031): saklama süresi dolanlar."""
        result = await self._s.execute(text(
            "DELETE FROM assistant_runs WHERE tenant_id = :t AND started_at < now() - CAST(:ttl AS interval)"),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def purge_conversations(self, older_than: timedelta) -> int:
        """Portal konuşma geçmişi (ADR-032): son iletisi saklama süresinden eski konuşmalar (iletiler CASCADE)."""
        result = await self._s.execute(text(
            "DELETE FROM conversations WHERE tenant_id = :t AND updated_at < now() - CAST(:ttl AS interval)"),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def purge_pending_attachments(self, older_than: timedelta) -> int:
        """Gönderilmemiş sohbet ekleri (ADR-038): konuşmaya hiç bağlanmamış, süresi dolmuş metinler."""
        result = await self._s.execute(text("""
            DELETE FROM conversation_attachments
             WHERE tenant_id = :t AND conversation_id IS NULL AND created_at < now() - CAST(:ttl AS interval)"""),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def purge_agent_checkpoints(self, older_than: timedelta) -> int:
        """Kesintili çalıştırma durumu (ADR-044): en yeni checkpoint'i eski thread'ler tümüyle silinir; bekleyen
        işlem kaydı (durum + zaman) denetim için kalır, argümanlar zaten karar anında siliniyor."""
        stale = [r.thread_id for r in await self._s.execute(text("""
            SELECT thread_id FROM agent_checkpoints WHERE tenant_id = :t
             GROUP BY thread_id HAVING max(created_at) < now() - CAST(:ttl AS interval)"""),
            {"t": self._t, "ttl": older_than})]
        for table in ("agent_checkpoint_writes", "agent_checkpoint_blobs", "agent_checkpoints"):
            await self._s.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t AND thread_id = ANY(:th)"),
                                  {"t": self._t, "th": stale})
        return len(stale)

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Araç kataloğu (ADR-048): gömmesi olmayan araçlar → (bağlantı, ad, gömülecek metin)."""
        rows = await self._s.execute(text("""
            SELECT t.connection_id, t.name, c.name AS connection, c.context, t.title, t.description FROM mcp_tools t
              JOIN mcp_connections c ON c.tenant_id = t.tenant_id AND c.id = t.connection_id
             WHERE t.tenant_id = :t AND t.embedding IS NULL ORDER BY t.listed_at LIMIT :n"""),
            {"t": self._t, "n": limit})
        return [(r.connection_id, r.name, tool_text(r.connection, r.title or r.name, r.description, r.context))
                for r in rows]

    async def set_tool_embeddings(self, items: list[tuple[UUID, str, list[float]]]) -> None:
        for connection_id, name, vector in items:
            await self._s.execute(text("""
                UPDATE mcp_tools SET embedding = CAST(:e AS vector)
                 WHERE tenant_id = :t AND connection_id = :c AND name = :n"""),
                {"t": self._t, "c": connection_id, "n": name, "e": _vector(vector)})

    async def purge_api_runs(self, older_than: timedelta) -> int:
        result = await self._s.execute(text(
            "DELETE FROM api_runs WHERE tenant_id = :t AND updated_at < now() - CAST(:ttl AS interval)"),
            {"t": self._t, "ttl": older_than})
        return result.rowcount or 0

    async def purge_sandbox_rows(self) -> int:
        """ADR-042: süresi dolan ham ek alanları boşaltılır, süresi dolan üretilen dosya kayıtları silinir."""
        raw = await self._s.execute(text("""
            UPDATE conversation_attachments SET raw_key = NULL, raw_expires_at = NULL
             WHERE tenant_id = :t AND raw_expires_at < now()"""), {"t": self._t})
        files = await self._s.execute(text(
            "DELETE FROM generated_files WHERE tenant_id = :t AND expires_at < now()"), {"t": self._t})
        return (raw.rowcount or 0) + (files.rowcount or 0)

    async def _audit(self, action: str, document_id: UUID, detail: dict) -> None:
        await self._s.execute(text("""
            INSERT INTO audit_log (tenant_id, actor_type, action, resource, detail)
            VALUES (:t, 'system', :a, :r, CAST(:d AS jsonb))
        """), {"t": self._t, "a": action, "r": str(document_id), "d": json.dumps(detail, ensure_ascii=False)})


class PgTenantJobScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgDocumentJobs]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgDocumentJobs(s, tenant_id)


class PgTenantDirectory:
    """Yalnızca kimlik listesi (göç 0009, SECURITY DEFINER); başka alan dönmez."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def tenant_ids(self) -> list[UUID]:
        async with self._sessions() as s:
            return list((await s.execute(text("SELECT tenant_ids()"))).scalars())


class PgLimits:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], defaults: Mapping[Limit, int]) -> None:
        self._sessions, self._defaults = sessions, defaults

    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await LimitsService(self._defaults, PgLimitStore(s)).effective(tenant_id)

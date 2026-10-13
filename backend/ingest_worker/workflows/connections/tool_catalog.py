"""Araç kataloğu gömmesi (ADR-048), connections modülünün tabloları: `mcp_tools`, `mcp_connections`.

Zamanlanmış iş (ingest_worker.main): portal-api'nin yazdığı araçların açıklamaları sistem anahtarıyla gömülür.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session


def tool_text(connection: str, title: str, description: str, context: str | None = None) -> str:
    """Aracın gömülen metni: bağlantı adı (+ kurumun bağlantı bilgisi: site, proje anahtarları) + başlık + açıklama.
    Bağlantı bilgisi soruyla sistemi eşler (ör. "SCRUM'daki hatalar" → Jira); ölçüm evals/tools."""
    where = f"{connection} ({' '.join(context.split())[:300]})" if context else connection
    return f"{where} · {title}: {description}"[:2000]


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


class PgToolCatalog:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Gömmesi olmayan araçlar → (bağlantı, ad, gömülecek metin)."""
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


class PgToolCatalogScope:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgToolCatalog]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgToolCatalog(s, tenant_id)

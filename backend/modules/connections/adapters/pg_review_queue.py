"""Operatörün MCP onay kuyruğu (connections, ADR-021): kiracılar arası salt okunur liste (ops-api)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine


class PgOpsMcpQueue:
    """mcp_review_queue (göç 0014): operatörün kiracılar arası onay kuyruğu, hisar_ops ile salt okunur. Kurumun kısa
    adını konsol ekler (platform dizini; tabloya JOIN yok, B1 — M6)."""

    def __init__(self, ro_engine: AsyncEngine) -> None:
        self._engine = ro_engine

    async def pending(self) -> list[dict[str, Any]]:
        async with self._engine.connect() as conn:
            rows = await conn.execute(text("""
                SELECT connection_id, tenant_id, name, url, catalog_slug, hosting, created_at
                  FROM mcp_review_queue WHERE status = 'pending' ORDER BY created_at"""))
            return [dict(r) for r in rows.mappings()]

    async def tenant_of(self, connection_id: UUID) -> UUID | None:
        async with self._engine.connect() as conn:
            return (await conn.execute(text("SELECT tenant_id FROM mcp_review_queue WHERE connection_id = :i"),
                                       {"i": connection_id})).scalar_one_or_none()

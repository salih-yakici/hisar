from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.errors import AppError
from portal_api.domain.mcp import McpConnection

_COLS = ("id, slug, name, catalog_slug, url, hosting, status, review_note, server_id, server_name, enabled_tools, "
         "created_at, reviewed_at, write_tools, context")


def _row(r) -> McpConnection:
    return McpConnection(r.id, r.slug, r.name, r.catalog_slug, r.url, r.hosting, r.status, r.review_note,
                         r.server_id, r.server_name, tuple(r.enabled_tools), r.created_at, r.reviewed_at,
                         tuple(r.write_tools), r.context)


class PgMcpRepository:
    """Kiracının MCP bağlantıları (göç 0014): RLS + açık tenant_id (kural 1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[McpConnection]:
        rows = await self._s.execute(text(f"SELECT {_COLS} FROM mcp_connections WHERE tenant_id = :t "
                                          "ORDER BY created_at"), {"t": self._t})
        return [_row(r) for r in rows]

    async def get(self, connection_id: UUID) -> McpConnection | None:
        row = (await self._s.execute(text(f"SELECT {_COLS} FROM mcp_connections WHERE tenant_id = :t AND id = :i"),
                                     {"t": self._t, "i": connection_id})).first()
        return _row(row) if row else None

    async def create(self, slug: str, name: str, catalog_slug: str | None, url: str, hosting: str,
                     server_name: str, server_id: str, created_by: UUID | None, context: str | None = None) -> UUID:
        try:
            async with self._s.begin_nested():
                return (await self._s.execute(text("""
                    INSERT INTO mcp_connections (tenant_id, slug, name, catalog_slug, url, hosting, server_name,
                                                 server_id, created_by, context)
                    VALUES (:t, :slug, :n, :c, :u, :h, :sn, :sid, :by, :ctx) RETURNING id"""),
                    {"t": self._t, "slug": slug, "n": name, "c": catalog_slug, "u": url, "h": hosting,
                     "sn": server_name, "sid": server_id, "by": created_by, "ctx": context})).scalar_one()
        except IntegrityError:
            raise AppError("mcp_connection_exists", 409, "Bu adla bir bağlantı zaten var") from None

    async def set_status(self, connection_id: UUID, status: str, note: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET status = :s, review_note = :n, reviewed_at = now(), updated_at = now()
             WHERE tenant_id = :t AND id = :i"""), {"t": self._t, "i": connection_id, "s": status, "n": note})

    async def set_tools(self, connection_id: UUID, tools: tuple[str, ...], write_tools: tuple[str, ...] = ()) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET enabled_tools = :tools, write_tools = :w, updated_at = now()
             WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "tools": list(tools), "w": list(write_tools)})

    async def set_note(self, connection_id: UUID, note: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET review_note = :n, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "n": note})

    async def set_context(self, connection_id: UUID, context: str | None) -> None:
        await self._s.execute(text("""
            UPDATE mcp_connections SET context = :ctx, updated_at = now() WHERE tenant_id = :t AND id = :i"""),
            {"t": self._t, "i": connection_id, "ctx": context})

    async def delete(self, connection_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM mcp_connections WHERE tenant_id = :t AND id = :i"),
                              {"t": self._t, "i": connection_id})

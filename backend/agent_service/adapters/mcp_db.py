"""McpDirectory'nin Postgres uygulaması: yalnızca onaylı bağlantılar, tenant_session (RLS) + açık tenant_id."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.ports import McpServer
from hisar_core.db import tenant_session

_APPROVED = text("""
    SELECT slug, name, server_name, write_tools, context, catalog_slug FROM mcp_connections
     WHERE tenant_id = :t AND status = 'approved' AND slug = ANY(:slugs)
     ORDER BY slug
""")


class DbMcpDirectory:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_APPROVED, {"t": tenant_id, "slugs": list(slugs)})
        return [McpServer(r.slug, r.name, r.server_name, tuple(r.write_tools), r.context, r.catalog_slug) for r in rows]

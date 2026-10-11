"""McpDirectory'nin Postgres uygulaması: yalnızca onaylı bağlantılar, tenant_session (RLS) + açık tenant_id."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from agent_service.ports import CatalogTool, McpServer
from hisar_core.db import tenant_session

_APPROVED = text("""
    SELECT slug, name, server_name, write_tools, context, catalog_slug FROM mcp_connections
     WHERE tenant_id = :t AND status = 'approved' AND slug = ANY(:slugs)
     ORDER BY slug
""")


# Kurumca açılmış araçlar: okuma listesi ya da onaylı yazma listesi (ADR-021/040), yalnızca onaylı bağlantı
_OPEN = """
      FROM mcp_tools t JOIN mcp_connections c ON c.tenant_id = t.tenant_id AND c.id = t.connection_id
     WHERE t.tenant_id = :t AND c.status = 'approved' AND c.slug = ANY(:slugs)
       AND (t.name = ANY(c.enabled_tools) OR t.name = ANY(c.write_tools))
"""
_TOOLS = text(f"SELECT c.slug, t.name, t.description, t.input_schema, t.embedding IS NOT NULL AS embedded {_OPEN}"
              " ORDER BY c.slug, t.name")
_RANK = text(f"SELECT c.slug, t.name, 1 - (t.embedding <=> CAST(:v AS vector)) AS score {_OPEN}"
             " AND t.embedding IS NOT NULL ORDER BY t.embedding <=> CAST(:v AS vector) LIMIT :n")


class DbMcpDirectory:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_APPROVED, {"t": tenant_id, "slugs": list(slugs)})
        return [McpServer(r.slug, r.name, r.server_name, tuple(r.write_tools), r.context, r.catalog_slug) for r in rows]

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_TOOLS, {"t": tenant_id, "slugs": list(slugs)})
        return [CatalogTool(r.slug, r.name, r.description, r.input_schema, r.embedded) for r in rows]

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_RANK, {"t": tenant_id, "slugs": list(slugs), "n": limit,
                                           "v": "[" + ",".join(f"{x:.6f}" for x in vector) + "]"})
        return [(r.slug, r.name, float(r.score)) for r in rows]

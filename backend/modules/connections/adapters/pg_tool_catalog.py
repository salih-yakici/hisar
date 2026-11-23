"""McpDirectory'nin Postgres uygulaması: yalnızca onaylı bağlantılar, tenant_session (RLS) + açık tenant_id."""
from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.connections.contract import CatalogTool, Condition, IdentityMode, McpServer, ToolRule
from modules.platform.contract import AuditLogFor

_APPROVED = text("""
    SELECT slug, name, server_name, write_tools, context, catalog_slug, identity_mode, user_server_name,
           allowed_groups
      FROM mcp_connections
     WHERE tenant_id = :t AND status = 'approved' AND slug = ANY(:slugs)
     ORDER BY slug
""")


# Kurumca açılmış araçlar: okuma listesi ya da onaylı yazma listesi (ADR-021/040), yalnızca onaylı bağlantı
_OPEN = """
      FROM mcp_tools t JOIN mcp_connections c ON c.tenant_id = t.tenant_id AND c.id = t.connection_id
     WHERE t.tenant_id = :t AND c.status = 'approved' AND c.slug = ANY(:slugs)
       AND (t.name = ANY(c.enabled_tools) OR t.name = ANY(c.write_tools))
"""
_TOOLS = text(f"SELECT c.slug, t.name, t.description, t.input_schema, t.embedding IS NOT NULL AS embedded, t.title "
              f"{_OPEN}"
              " ORDER BY c.slug, t.name")
_RANK = text(f"SELECT c.slug, t.name, 1 - (t.embedding <=> CAST(:v AS vector)) AS score {_OPEN}"
             " AND t.embedding IS NOT NULL ORDER BY t.embedding <=> CAST(:v AS vector) LIMIT :n")


_RULES = text("""
    SELECT r.id, r.name, c.slug, r.tool, r.conditions, r.effect, r.message, r.assistants, r.channels, r.position,
           r.approvers
      FROM tool_rules r JOIN mcp_connections c ON c.tenant_id = r.tenant_id AND c.id = r.connection_id
     WHERE r.tenant_id = :t AND r.enabled AND c.slug = ANY(:slugs) ORDER BY r.position, r.updated_at
""")


class PgToolCatalog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], audit: AuditLogFor) -> None:
        self._sessions, self._audit = sessions, audit           # denetim kaydı platform sözleşmesiyle (HS)

    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_APPROVED, {"t": tenant_id, "slugs": list(slugs)})
        return [McpServer(r.slug, r.name, r.server_name, tuple(r.write_tools), r.context, r.catalog_slug,
                          IdentityMode(r.identity_mode), r.user_server_name, tuple(r.allowed_groups)) for r in rows]

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_TOOLS, {"t": tenant_id, "slugs": list(slugs)})
        return [CatalogTool(r.slug, r.name, r.description, r.input_schema, r.embedded, r.title) for r in rows]

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_RANK, {"t": tenant_id, "slugs": list(slugs), "n": limit,
                                           "v": "[" + ",".join(f"{x:.6f}" for x in vector) + "]"})
        return [(r.slug, r.name, float(r.score)) for r in rows]

    async def rules(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[ToolRule]:
        if not slugs:
            return []
        async with tenant_session(self._sessions, tenant_id) as s:
            rows = await s.execute(_RULES, {"t": tenant_id, "slugs": list(slugs)})
        out = []
        for r in rows:
            conditions = r.conditions if isinstance(r.conditions, list) else json.loads(r.conditions)
            out.append(ToolRule(r.id, r.name, r.slug, r.tool,
                                tuple(Condition(c["field"], c["op"], c.get("value")) for c in conditions),
                                r.effect, r.message, tuple(r.assistants), tuple(r.channels), True, r.position,
                                tuple(r.approvers or ())))
        return out

    async def record_rule(self, tenant_id: UUID, rule_id: UUID, tool: str, effect: str) -> None:
        async with tenant_session(self._sessions, tenant_id) as s:
            await self._audit(s, tenant_id).append("tool_rule.applied", str(rule_id), {"tool": tool, "effect": effect})

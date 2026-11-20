"""`ConnectionsTablesFor`'un uygulaması: çağıranın açık transaction'ında bağlantı tabloları (portalın kiracı işlemi)."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from modules.connections.adapters.pg_api_connections import PgApiConnectionRepository
from modules.connections.adapters.pg_group_refs import PgConnectionGroupRefs
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_rules import PgToolRuleRepository


class PgConnectionsTables:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self.mcp = PgMcpRepository(session, tenant_id)
        self.api_connections = PgApiConnectionRepository(session, tenant_id)
        self.tool_rules = PgToolRuleRepository(session, tenant_id)
        self.group_refs = PgConnectionGroupRefs(session, tenant_id)     # grup silmede sayım / temizlik (YT3 K6)

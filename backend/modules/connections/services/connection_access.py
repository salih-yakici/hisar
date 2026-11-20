"""Bağlantının kullanır grupları (YT3 K9): `ConnectionAccess` uygulaması. Kademe yalnızca kullanır (bağlantı sır
taşır; düzenleme ve silme modül izninde). Kural çalışma anında harness'te (`CallerKey.may_use`): grubu dışındaki
kişinin koşusunda bağlantının araçları ajana hiç verilmez."""
from __future__ import annotations

from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.connections.contract import McpConnection
from modules.connections.ports import ConnectionsScope
from modules.platform.contract import normalize_groups


class ConnectionAccessService:
    def __init__(self, scope: ConnectionsScope) -> None:
        self._scope = scope

    async def set_access(self, actor: Principal, connection_id: UUID, groups: list[str]) -> McpConnection:
        """Boş = kurumdaki herkes; en çok `resource_groups_max`. Hemen geçerli (sonraki koşu); denetime eski ve yeni."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            cap = (await uow.effective_limits())[Limit.RESOURCE_GROUPS_MAX]
            current = await uow.mcp.get(connection_id)
            if current is None:
                raise AppError("not_found", 404, "Bağlantı bulunamadı")
            after = normalize_groups(groups, cap)
            await uow.mcp.set_allowed_groups(connection_id, after)
            if after != current.allowed_groups:
                await uow.audit.append("connection.access", resource=str(connection_id), actor_type="user",
                                       detail={"by": actor.subject, "old_groups": list(current.allowed_groups),
                                               "groups": list(after)})
            updated = await uow.mcp.get(connection_id)
        assert updated is not None
        return updated

"""Kullanıcıların bağlı hesapları (ADR-072, KK3): "Bağlı hesaplarım", yönetici sayıları, kurum genelinde kapat.
Yalnızca kayıt (göç 0063) ve geçidin silme ucu; OAuth sunucusu gerekmez (kullanıcı kipi kapalı kurulumda da açılır)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level
from modules.connections.contract import McpConnection
from modules.connections.ports import ConnectionsScope, McpGateway
from modules.connections.services.oauth_flow import user_server


class McpLinks:
    def __init__(self, scope: ConnectionsScope, gateway: McpGateway) -> None:
        self._scope, self._gateway = scope, gateway

    async def mine(self, actor: Principal) -> list[tuple[McpConnection, datetime | None]]:
        """Bağlı hesaplarım (KK3, her rol): onaylı kullanıcı / karma kip bağlantılar ve kullanıcının bağlanma
        zamanı (bağlı değilse None). Belirteç ve süresi görünmez (geçit yeniler). Kullanamadığı (grubu dışındaki,
        YT3 K9) bağlantı listede yok: aracı ona hiç verilmez, hesap bağlamak anlamsız."""
        manager = Level.USE if actor.can(Perm.CONTENT_VIEW_ALL) else None
        async with self._scope(actor.tenant_id) as uow:
            connections = [c for c in await uow.mcp.list() if c.identity_mode != "tenant" and c.status == "approved"
                           and level(actor.groups, Grants(c.allowed_groups), manager) is not None]
            links = await uow.mcp.links_of(actor.subject)
        return [(c, links.get(c.id)) for c in connections]

    async def counts(self, actor: Principal) -> dict[UUID, int]:
        """Yönetici görünümü: bağlantı başına bağlı kişi sayısı."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.mcp.link_counts()

    async def revoke_all(self, actor: Principal, connection_id: UUID) -> int:
        """Kurum genelinde kapat (KK3): bağlantıdaki bütün kullanıcı belirteçleri geçitten silinir; herkes yeniden
        bağlamalı. Silinen sayısı döner (denetim kaydında yalnızca sayı)."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection = await uow.mcp.get(connection_id)
            subjects = await uow.mcp.linked_users(connection_id) if connection else []
        if connection is None or connection.identity_mode == "tenant":
            raise AppError("not_found", 404, "Bağlantı bulunamadı")
        server = user_server(connection)
        for subject in subjects:
            await self._gateway.delete_user_token(server, subject)
            async with self._scope(actor.tenant_id) as uow:
                await uow.mcp.unlink_user(connection_id, subject)     # yarıda kalırsa kalanlar yeniden denenir
        async with self._scope(actor.tenant_id) as uow:
            await uow.audit.append("mcp.user_links_revoked", resource=str(connection_id), actor_type="user",
                                   detail={"by": actor.subject, "count": len(subjects)})
        return len(subjects)

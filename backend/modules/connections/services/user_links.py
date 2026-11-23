"""Kullanıcıların bağlı hesapları (ADR-072, KK3): "Bağlı hesaplarım", yönetici sayıları, kurum genelinde kapat.
Yalnızca kayıt (göç 0063) ve geçidin silme ucu; OAuth sunucusu gerekmez (kullanıcı kipi kapalı kurulumda da açılır)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.connections.contract import ConnectionStatus, McpConnection
from modules.connections.ports import ConnectionsScope, McpGateway
from modules.connections.services.oauth_flow import may_link, user_server


class McpLinks:
    def __init__(self, scope: ConnectionsScope, gateway: McpGateway) -> None:
        self._scope, self._gateway = scope, gateway

    async def mine(self, actor: Principal) -> list[tuple[McpConnection, datetime | None]]:
        """Bağlı hesaplarım (KK3, her rol): onaylı kullanıcı / karma kip bağlantılar ve kullanıcının bağlanma
        zamanı (bağlı değilse None). Belirteç ve süresi görünmez (geçit yeniler). Kullanamadığı (grubu dışındaki,
        YT3 K9; `may_link`) bağlantı listede yok: aracı ona hiç verilmez, hesap bağlamak anlamsız."""
        async with self._scope(actor.tenant_id) as uow:
            connections = [c for c in await uow.mcp.list() if c.links_users() and c.status == ConnectionStatus.APPROVED
                           and may_link(actor, c)]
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
        if connection is None or not connection.links_users():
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

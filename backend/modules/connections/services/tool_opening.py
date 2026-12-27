"""Bağlantının araçlarını asistanlara açma (docs/03 › MCP, ADR-021 / ADR-040): okuma ve onaylı yazma listeleri, dört
göz isteği, katalog ve takım izni."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.connections.contract import ConnectionKind, ConnectionStatus, McpConnection, McpTool, team_sync_job
from modules.connections.domain.api_operations import as_tools, label
from modules.connections.domain.api_tools import Operation
from modules.connections.domain.mcp import check_tools
from modules.connections.ports import ConnectionsScope, ConnectionsUnit
from modules.platform.contract import ChangeKind, ChangeRequest, ChangeStatus, Proposal, change, decided_audit, digest


class ToolOpening:
    def __init__(self, scope: ConnectionsScope,
                 list_tools: Callable[[McpConnection], Awaitable[list[McpTool]]]) -> None:
        """`list_tools`: bağlantının araçları bağlı sistemden (geçit)."""
        self._scope, self._list = scope, list_tools

    async def set_tools(self, actor: Principal, connection_id: UUID, tools: list[str],
                        write_tools: list[str] | None = None, approved: ChangeRequest | None = None) -> McpConnection:
        """Dört göz (ADR-052): `four_eyes_write` açıksa bağlantıya yeni yazma aracı eklemek istek olur."""
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection = _approved(await uow.mcp.get(connection_id))
        # Ağ çağrısı kilit altında yapılmaz; REST uçları kilit altında veritabanından okunur
        listed = [] if connection.kind == ConnectionKind.API else await self._list(connection)
        pending = None
        async with self._scope(actor.tenant_id) as uow:
            connection = _approved(await uow.mcp.lock(connection_id))
            ops: dict[str, Operation] = {}
            if connection.kind == ConnectionKind.API:
                ops = {o.name: o for o in await uow.api_connections.operations(connection_id)}
                listed = as_tools(ops.values())
                if any(t not in ops for t in (*tools, *(write_tools or ()))):
                    raise AppError("change_request_stale", 409, "Uçlar bu arada değişti; listeyi yenile")
            chosen, writes = check_tools(tools, listed,
                                         connection.write_tools if write_tools is None else write_tools)
            state = digest([list(connection.enabled_tools), list(connection.write_tools)])
            if approved is not None:
                if approved.fingerprint != state:
                    raise AppError("change_request_stale", 409, "Araçlar istekten sonra değişti; yeniden iste")
                # Karar değişiklikle aynı işlemde (CY2 K6): istek arada sonuçlandıysa araç da açılmaz
                await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
            elif set(writes) - set(connection.write_tools) and (await uow.approvals.rules()).write:
                pending = await uow.approvals.propose(actor.subject, Proposal(
                    ChangeKind.MCP_WRITE_TOOLS, str(connection_id), connection.name,
                    {"connection_id": str(connection_id), "tools": list(chosen), "write_tools": list(writes)}, state,
                    [change("write_tools", list(connection.write_tools), list(writes)),
                     *(change("write_tools", "—", label(ops[t])) for t in writes          # REST: ne çalışacak
                       if t in ops and t not in connection.write_tools),
                     *([change("tools", list(connection.enabled_tools), list(chosen))]
                       if tuple(chosen) != tuple(connection.enabled_tools) else [])]))
            updated = connection if pending else await self._apply(uow, actor, connection, chosen, writes, listed,
                                                                   approved)
        if pending is not None:
            raise pending
        return updated

    async def _apply(self, uow: ConnectionsUnit, actor: Principal, connection: McpConnection, chosen: tuple[str, ...],
                     writes: tuple[str, ...], listed: list[McpTool], approved: ChangeRequest | None) -> McpConnection:
        await uow.mcp.set_tools(connection.id, chosen, writes)
        await uow.mcp.save_catalog(connection.id, listed)
        await uow.jobs.enqueue(team_sync_job(actor.tenant_id, uuid4().hex))   # izin LiteLLM'e iş akışıyla
        await uow.audit.append("mcp.tools_updated", resource=str(connection.id), actor_type="user",
                               detail={"by": actor.subject, "tools": list(chosen)})
        if writes != connection.write_tools:
            await uow.audit.append("mcp.write_tools_changed", resource=str(connection.id), actor_type="user",
                                   detail={"write_tools": list(writes),
                                           **(decided_audit(actor, approved) if approved
                                              else {"by": actor.subject})})
        return found(await uow.mcp.get(connection.id))


async def stored_tools(uow: ConnectionsUnit, connection_id: UUID) -> list[McpTool]:
    """REST bağlantısının araçları: geçidin listesinden değil, kayıtlı uçlardan. Kilit altında: katalog yazımı uç
    düzenlemeyle yarışmasın."""
    found(await uow.mcp.lock(connection_id))
    return as_tools(await uow.api_connections.operations(connection_id))


def _approved(connection: McpConnection | None) -> McpConnection:
    if found(connection).status != ConnectionStatus.APPROVED:
        raise AppError("mcp_not_approved", 409, "Bağlantı henüz onaylanmadı")
    return found(connection)


def found(connection: McpConnection | None) -> McpConnection:
    if connection is None:
        raise AppError("not_found", 404, "Bağlantı bulunamadı")
    return connection

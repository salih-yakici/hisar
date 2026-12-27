"""REST bağlantısının uçlarını sonradan ekleme, düzenleme, silme (ADR-051 eki, ARC; `connections.manage`).

Yeni uç kapalı eklenir (açma `set_tools`, yazmada dört göz). Anlamı değişen uç yeni ad alır; eski ad açık listelerden,
katalogdan ve takım izninden aynı işlemde düşer, kuralları `rule_changes` ile işlenir. Üç işlem de bağlantı satırını
kilitler: araç açma (`ToolOpening`) ile yarışamaz. Ağ çağrısı yok. Temel adres değişmez. Denetim kaydında yol, örnek
değer ve gövde yok.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.connections.contract import (
    ConnectionKind,
    ConnectionStatus,
    Health,
    McpConnection,
    RemovedOperation,
    RuleOutcome,
    RuleResult,
    SavedOperation,
    team_sync_job,
)
from modules.connections.domain import api_operations as operations
from modules.connections.domain.api_tools import Operation, manual_operation, to_row
from modules.connections.domain.tool_rules import schema_warnings
from modules.connections.ports import ConnectionsScope, ConnectionsUnit
from modules.connections.services.provisioning import request_hash

IDEMPOTENCY_SCOPE = "connections.add_operation"
_RULE_ACTIONS = {RuleOutcome.MOVED: "tool_rule.moved", RuleOutcome.DISABLED: "tool_rule.disabled"}


class ApiOperationsService:
    def __init__(self, scope: ConnectionsScope) -> None:
        self._scope = scope

    async def add(self, actor: Principal, connection_id: UUID, operation: dict[str, Any],
                  idempotency_key: str | None = None) -> SavedOperation:
        actor.require(Perm.CONNECTIONS_MANAGE)
        asked = manual_operation(operation)
        async with self._scope(actor.tenant_id) as uow:
            connection, ops = await _locked(uow, connection_id)
            if idempotency_key:                              # anahtar, uç ve sonuç tek işlemde: hata hepsini geri alır
                stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key,
                                                       _request_hash(connection_id, asked))
                if stored is not None:
                    op = _found(ops, str(stored["name"]))
                    health = (await uow.api_connections.operations_health(connection_id)).get(op.name, Health())
                    return SavedOperation(op, health, stored["renamed_from"], (), await _warnings(uow, connection, op))
            limit = (await uow.effective_limits())[Limit.API_OPERATIONS_PER_CONNECTION]
            if len(ops) >= limit:
                raise AppError("api_operation_limit_reached", 409, f"Bağlantı başına en çok {limit} işlem")
            op = await _named(uow, connection, asked, ops)
            await uow.api_connections.add_operation(connection_id, op)
            await _save_catalog(uow, connection)
            await _audit(uow, actor, "mcp.operation_added", connection_id, op)
            warnings = await _warnings(uow, connection, op)
            renamed = asked.name if asked.name != op.name else None
            if idempotency_key:
                await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key,
                                               {"name": op.name, "renamed_from": renamed})
        return SavedOperation(op, Health(), renamed, (), warnings)

    async def update(self, actor: Principal, connection_id: UUID, name: str,
                     operation: dict[str, Any]) -> SavedOperation:
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection, ops = await _locked(uow, connection_id)
            old = _found(ops, name)
            op = operations.edited(old, operation)
            results: tuple[RuleResult, ...] = ()
            if not operations.same_meaning(old, op):
                await uow.api_connections.retire_name(connection_id, old.name)
                op = await _named(uow, connection, op, ops)
                results = await _drop(uow, actor, connection, old.name, op.name)
            await uow.api_connections.replace_operation(connection_id, old.name, op,
                                                        keep_health=operations.same_request(old, op))
            await _save_catalog(uow, connection)
            renamed = old.name if op.name != old.name else None
            await _audit(uow, actor, "mcp.operation_updated", connection_id, op, renamed)
            warnings = await _warnings(uow, connection, op)
            health = (await uow.api_connections.operations_health(connection_id)).get(op.name, Health())
        return SavedOperation(op, health, renamed, results, warnings)

    async def delete(self, actor: Principal, connection_id: UUID, name: str) -> RemovedOperation:
        actor.require(Perm.CONNECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            connection, ops = await _locked(uow, connection_id)
            old = _found(ops, name)
            await uow.api_connections.retire_name(connection_id, old.name)
            await uow.api_connections.remove_operation(connection_id, old.name)
            results = await _drop(uow, actor, connection, old.name, None)
            await _save_catalog(uow, connection)
            await _audit(uow, actor, "mcp.operation_deleted", connection_id, old)
        return RemovedOperation(old.name, results)


def _request_hash(connection_id: UUID, asked: Operation) -> str:
    """Örnek değer özete girmez."""
    row = to_row(replace(asked, params=tuple(replace(p, example=None) for p in asked.params)))
    return request_hash({"connection": connection_id, "operation": row})


async def _locked(uow: ConnectionsUnit, connection_id: UUID) -> tuple[McpConnection, list[Operation]]:
    connection = await uow.mcp.lock(connection_id)
    if connection is None or connection.kind != ConnectionKind.API:
        raise AppError("not_found", 404, "API bağlantısı bulunamadı")
    return connection, await uow.api_connections.operations(connection_id)


def _found(ops: list[Operation], name: str) -> Operation:
    op = next((o for o in ops if o.name == name), None)
    if op is None:
        raise AppError("not_found", 404, "İşlem bulunamadı")
    return op


async def _named(uow: ConnectionsUnit, connection: McpConnection, op: Operation, ops: list[Operation]) -> Operation:
    retired = await uow.api_connections.retired_names(connection.id)
    return replace(op, name=operations.unique_name(op.name, connection.slug, [o.name for o in ops], retired))


async def _drop(uow: ConnectionsUnit, actor: Principal, connection: McpConnection, old: str,
                new: str | None) -> tuple[RuleResult, ...]:
    """Bırakılan ad: açık listelerden ve takım izninden düşer; ona bağlı kurallar işlenir, her biri denetim kaydında
    (kural onay akışından geçmez, bu yüzden iz bırakır)."""
    if old in (*connection.enabled_tools, *connection.write_tools):
        await uow.mcp.set_tools(connection.id, tuple(t for t in connection.enabled_tools if t != old),
                                tuple(t for t in connection.write_tools if t != old))
        await uow.jobs.enqueue(team_sync_job(actor.tenant_id, uuid4().hex))
    changes = operations.rule_changes(await uow.tool_rules.list(), connection.slug, old, new)
    for c in changes:
        if c.rule is not None:
            await uow.tool_rules.update(c.result.id, c.rule, connection.id)
            await uow.audit.append(_RULE_ACTIONS[c.result.outcome], resource=str(c.result.id), actor_type="user",
                                   detail={"by": actor.subject, "name": c.result.name, "effect": c.result.effect,
                                           "tool": old, "new_tool": new})
    return tuple(c.result for c in changes)


async def _save_catalog(uow: ConnectionsUnit, connection: McpConnection) -> None:
    if connection.status == ConnectionStatus.APPROVED:
        await uow.mcp.save_catalog(connection.id,
                                   operations.as_tools(await uow.api_connections.operations(connection.id)))


async def _warnings(uow: ConnectionsUnit, connection: McpConnection, op: Operation) -> tuple[str, ...]:
    """Uca bağlı kuralların, girdide artık olmayan alana bakan koşulları."""
    schema = op.input_schema()
    return tuple(f"{r.name}: {w}" for r in await uow.tool_rules.list()
                 if r.connection == connection.slug and r.tool == op.name for w in schema_warnings(r, schema))


async def _audit(uow: ConnectionsUnit, actor: Principal, action: str, connection_id: UUID, op: Operation,
                 renamed_from: str | None = None) -> None:
    await uow.audit.append(action, resource=str(connection_id), actor_type="user",
                           detail={"by": actor.subject, "name": op.name, "method": op.method, "kind": op.kind,
                                   **({"renamed_from": renamed_from} if renamed_from else {})})

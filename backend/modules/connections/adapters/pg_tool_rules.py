"""Bağlı sistem araçları için kurum kuralları (göç 0042, ADR-049): RLS + açık tenant_id (ANAYASA §7.1)."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from modules.connections.contract import Condition, ToolRule

_SELECT = """
    SELECT r.id, r.name, r.enabled, c.slug, r.tool, r.conditions, r.effect, r.message, r.assistants, r.channels,
           r.position, r.approvers
      FROM tool_rules r JOIN mcp_connections c ON c.tenant_id = r.tenant_id AND c.id = r.connection_id
     WHERE r.tenant_id = :t {where} ORDER BY r.position, r.updated_at"""


def conditions_of(raw: Any) -> tuple[Condition, ...]:
    """JSONB koşul listesi (psycopg çözülmüş ya da metin verir) → koşullar."""
    conds: list[dict[str, Any]] = json.loads(raw) if isinstance(raw, str | bytes | bytearray) else raw
    return tuple(Condition(c["field"], c["op"], c.get("value")) for c in conds)


def _rule(r: Row[Any]) -> ToolRule:
    return ToolRule(r.id, r.name, r.slug, r.tool, conditions_of(r.conditions),
                    r.effect, r.message, tuple(r.assistants), tuple(r.channels), r.enabled, r.position,
                    tuple(r.approvers or ()))


def _conditions(rule: ToolRule) -> str:
    return json.dumps([{"field": c.field, "op": c.op, "value": c.value} for c in rule.conditions], ensure_ascii=False)


class PgToolRuleRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    async def list(self) -> list[ToolRule]:
        return [_rule(r) for r in await self._s.execute(text(_SELECT.format(where="")), {"t": self._t})]

    async def get(self, rule_id: UUID) -> ToolRule | None:
        row = (await self._s.execute(text(_SELECT.format(where="AND r.id = :id")),
                                     {"t": self._t, "id": rule_id})).first()
        return _rule(row) if row else None

    async def create(self, rule: ToolRule, connection_id: UUID, actor: str) -> UUID:
        return (await self._s.execute(text("""
            INSERT INTO tool_rules (tenant_id, name, enabled, connection_id, tool, conditions, effect, message,
                                    assistants, channels, approvers, position, created_by)
            VALUES (:t, :n, :en, :c, :tool, CAST(:cond AS jsonb), :ef, :m, :a, :ch, :ap,
                    (SELECT coalesce(max(position), -1) + 1 FROM tool_rules WHERE tenant_id = :t), :by)
            RETURNING id"""),
            {"t": self._t, "n": rule.name, "en": rule.enabled, "c": connection_id, "tool": rule.tool,
             "cond": _conditions(rule), "ef": rule.effect, "m": rule.message, "a": list(rule.assistants),
             "ch": list(rule.channels), "ap": list(rule.approvers), "by": actor})).scalar_one()

    async def update(self, rule_id: UUID, rule: ToolRule, connection_id: UUID) -> None:
        await self._s.execute(text("""
            UPDATE tool_rules SET name = :n, enabled = :en, connection_id = :c, tool = :tool,
                   conditions = CAST(:cond AS jsonb), effect = :ef, message = :m, assistants = :a, channels = :ch,
                   approvers = :ap, updated_at = now()
             WHERE tenant_id = :t AND id = :id"""),
            {"t": self._t, "id": rule_id, "n": rule.name, "en": rule.enabled, "c": connection_id, "tool": rule.tool,
             "cond": _conditions(rule), "ef": rule.effect, "m": rule.message, "a": list(rule.assistants),
             "ch": list(rule.channels), "ap": list(rule.approvers)})

    async def delete(self, rule_id: UUID) -> None:
        await self._s.execute(text("DELETE FROM tool_rules WHERE tenant_id = :t AND id = :id"),
                              {"t": self._t, "id": rule_id})

    async def reorder(self, ids: list[UUID]) -> None:
        for position, rule_id in enumerate(ids):
            await self._s.execute(text("UPDATE tool_rules SET position = :p WHERE tenant_id = :t AND id = :id"),
                                  {"t": self._t, "id": rule_id, "p": position})

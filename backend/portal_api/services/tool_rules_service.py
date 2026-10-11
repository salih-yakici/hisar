"""Bağlı sistem araçları için kurum kuralları (ADR-049, owner/admin): ekle, düzenle, sırala, sil, dene.

Kural katalogdaki bir araca (ya da bağlantının bütün araçlarına) bağlanır; "onay iste" yalnızca onaylı yazma
aracında. Koşuldaki alan aracın girdi şemasında yoksa uyarı döner (engel değil). Denetim kaydında kural adı ve
sonucu; koşul değerleri değil (kurumun iç bilgisi olabilir).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from uuid import UUID

from hisar_core import tool_rules
from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.tool_rules import ToolRule, Verdict
from portal_api.ports import TenantScope


@dataclass(frozen=True)
class SavedRule:
    rule: ToolRule
    warnings: tuple[str, ...]


class ToolRulesService:
    def __init__(self, scope: TenantScope) -> None:
        self._scope = scope

    async def list(self, actor: Principal) -> list[ToolRule]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.tool_rules.list()

    async def _resolve(self, uow, rule: ToolRule) -> tuple[ToolRule, UUID, tuple[str, ...]]:
        connection = next((c for c in await uow.mcp.list() if c.slug == rule.connection), None)
        if connection is None:
            raise AppError("tool_rule_invalid", 422, "Bağlantı bulunamadı")
        catalog = {t.name: t for t in await uow.mcp.catalog(connection.id)}
        clean = tool_rules.clean_rule(rule, frozenset(connection.write_tools), frozenset(catalog) or None)
        assistants = {a.slug for a in await uow.assistants.list()}
        unknown = [a for a in clean.assistants if a not in assistants]
        if unknown:
            raise AppError("tool_rule_invalid", 422, f"Bilinmeyen asistan: {', '.join(unknown)}")
        schema = catalog[clean.tool].input_schema if clean.tool in catalog else None
        return clean, connection.id, tool_rules.schema_warnings(clean, schema)

    async def create(self, actor: Principal, rule: ToolRule) -> SavedRule:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            if len(await uow.tool_rules.list()) >= (await uow.effective_limits())[Limit.TOOL_RULES_PER_TENANT]:
                raise AppError("tool_rule_limit_reached", 409, "Kural sınırı doldu")
            clean, connection_id, warnings = await self._resolve(uow, rule)
            rule_id = await uow.tool_rules.create(clean, connection_id, actor.subject)
            await uow.audit.append("tool_rule.created", resource=str(rule_id), actor_type="user",
                                   detail={"by": actor.subject, "name": clean.name, "effect": clean.effect})
            saved = await uow.tool_rules.get(rule_id)
        assert saved is not None
        return SavedRule(saved, warnings)

    async def update(self, actor: Principal, rule_id: UUID, rule: ToolRule) -> SavedRule:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            _found(await uow.tool_rules.get(rule_id))
            clean, connection_id, warnings = await self._resolve(uow, rule)
            await uow.tool_rules.update(rule_id, clean, connection_id)
            await uow.audit.append("tool_rule.updated", resource=str(rule_id), actor_type="user",
                                   detail={"by": actor.subject, "name": clean.name, "effect": clean.effect,
                                           "enabled": clean.enabled})
            saved = await uow.tool_rules.get(rule_id)
        assert saved is not None
        return SavedRule(saved, warnings)

    async def delete(self, actor: Principal, rule_id: UUID) -> None:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            rule = _found(await uow.tool_rules.get(rule_id))
            await uow.tool_rules.delete(rule_id)
            await uow.audit.append("tool_rule.deleted", resource=str(rule_id), actor_type="user",
                                   detail={"by": actor.subject, "name": rule.name})

    async def reorder(self, actor: Principal, ids: list[UUID]) -> list[ToolRule]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            current = {r.id for r in await uow.tool_rules.list()}
            if set(ids) != current or len(ids) != len(current):
                raise AppError("tool_rule_invalid", 422, "Sıra bütün kuralları bir kez içermeli")
            await uow.tool_rules.reorder(ids)
            await uow.audit.append("tool_rule.reordered", resource=None, actor_type="user",
                                   detail={"by": actor.subject, "count": len(ids)})
            return await uow.tool_rules.list()

    async def test(self, actor: Principal, connection: str, tool: str, arguments: dict,
                   assistant: str = "", channel: str = "portal", draft: ToolRule | None = None) -> Verdict:
        """Kaydetmeden dene: kayıtlı kurallar (ve verilmişse düzenlenen taslak kural, sırası korunarak)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            rules = await uow.tool_rules.list()
            conn = next((c for c in await uow.mcp.list() if c.slug == connection), None)
            if conn is None:
                raise AppError("tool_rule_invalid", 422, "Bağlantı bulunamadı")
            if draft is not None:
                clean, _, _ = await self._resolve(uow, draft)
                rules = [r for r in rules if r.id != draft.id]
                position = next((r.position for r in await uow.tool_rules.list() if r.id == draft.id), 10**6)
                rules.append(replace(clean, position=position))
        return tool_rules.evaluate(rules, connection, tool, arguments, assistant, channel, tool in conn.write_tools)


def _found(rule: ToolRule | None) -> ToolRule:
    if rule is None:
        raise AppError("not_found", 404, "Kural bulunamadı")
    return rule

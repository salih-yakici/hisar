"""Bağlı sistem araçları için kurum kuralları (ADR-049, owner/admin): ekle, düzenle, sırala, sil, dene.

Kural katalogdaki bir araca (ya da bağlantının bütün araçlarına) bağlanır; "onay iste" yalnızca onaylı yazma
aracında. Koşuldaki alan aracın girdi şemasında yoksa uyarı döner (engel değil). Denetim kaydında kural adı ve
sonucu; koşul değerleri değil (kurumun iç bilgisi olabilir).
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.connections.contract import Condition, SavedRule, ToolRule, Verdict
from modules.connections.contract import evaluate as evaluate_rules
from modules.connections.domain.tool_rules import clean_rule, schema_warnings
from modules.connections.ports import ConnectionsScope, ConnectionsUnit
from modules.platform.contract import (
    FOUR_EYES_MIN_REVIEWERS,
    ChangeKind,
    ChangeRequest,
    ChangeStatus,
    PendingApprovalError,
    Proposal,
    change,
    decided_audit,
    digest,
)


class ToolRulesService:
    def __init__(self, scope: ConnectionsScope) -> None:
        self._scope = scope

    async def list(self, actor: Principal) -> list[ToolRule]:
        actor.require(Perm.CONNECTIONS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            return await uow.tool_rules.list()

    async def _resolve(self, uow: ConnectionsUnit, rule: ToolRule) -> tuple[ToolRule, UUID, tuple[str, ...]]:
        connection = next((c for c in await uow.mcp.list() if c.slug == rule.connection), None)
        if connection is None:
            raise AppError("tool_rule_invalid", 422, "Bağlantı bulunamadı")
        catalog = {t.name: t for t in await uow.mcp.catalog(connection.id)}
        clean = clean_rule(rule, frozenset(connection.write_tools), frozenset(catalog) or None)
        assistants = await uow.assistants.slugs()                  # studio sözleşmesi (`AssistantSlugs`, M4)
        unknown = [a for a in clean.assistants if a not in assistants]
        if unknown:
            raise AppError("tool_rule_invalid", 422, f"Bilinmeyen asistan: {', '.join(unknown)}")
        if clean.effect == "second":                 # dört göz (KK-B): onaylayıcı isteyenden başka bir yönetici
            admins = {str(a[0]) for a in await uow.approvals.admins()}
            if len(admins) < FOUR_EYES_MIN_REVIEWERS:
                raise AppError("four_eyes_needs_two_admins", 409,
                               "İkinci kişi onaylar için kurumda onay yetkisi olan en az iki kişi olmalı")
            if any(a not in admins for a in clean.approvers):
                raise AppError("tool_rule_invalid", 422, "Onaylayıcı onay yetkisi olan biri olmalı")
        schema = catalog[clean.tool].input_schema if clean.tool in catalog else None
        return clean, connection.id, schema_warnings(clean, schema)

    async def _gate(self, uow: ConnectionsUnit, actor: Principal, approved: ChangeRequest | None, op: str,
                    target: str, label: str, payload: dict[str, Any],
                    summary: list[dict[str, Any]]) -> PendingApprovalError | None:
        """Dört göz (ADR-052): `four_eyes_rules` açıksa istek; onaylı istekte kurallar istekten sonra değiştiyse
        geçersiz (parmak izi bütün kural listesi)."""
        state = digest([rule_to_dict(r) | {"id": str(r.id), "position": r.position}
                        for r in await uow.tool_rules.list()])
        if approved is not None:
            if approved.fingerprint != state:
                raise AppError("change_request_stale", 409, "Kurallar istekten sonra değişti; isteği yeniden gönder")
            # Karar kural değişikliğiyle aynı işlemde (CY2 K6): istek arada sonuçlandıysa değişiklik de olmaz
            await uow.approvals.decide(approved.id, ChangeStatus.APPROVED, actor.subject, None)
            return None
        if not (await uow.approvals.rules()).rules:
            return None
        return await uow.approvals.propose(actor.subject, Proposal(ChangeKind.TOOL_RULES, target, label,
                                                                   {"op": op, **payload}, state, summary))

    def _by(self, actor: Principal, approved: ChangeRequest | None) -> dict[str, Any]:
        return decided_audit(actor, approved) if approved else {"by": actor.subject}

    async def create(self, actor: Principal, rule: ToolRule, approved: ChangeRequest | None = None) -> SavedRule:
        actor.require(Perm.TOOL_RULES_MANAGE)
        saved: ToolRule | None = None
        async with self._scope(actor.tenant_id) as uow:
            if len(await uow.tool_rules.list()) >= (await uow.effective_limits())[Limit.TOOL_RULES_PER_TENANT]:
                raise AppError("tool_rule_limit_reached", 409, "Kural sınırı doldu")
            clean, connection_id, warnings = await self._resolve(uow, rule)
            pending = await self._gate(uow, actor, approved, "create", f"new:{clean.name}"[:120],
                                       f"Yeni kural: {clean.name}", {"rule": rule_to_dict(clean)},
                                       _rule_changes(None, clean))
            if pending is None:
                rule_id = await uow.tool_rules.create(clean, connection_id, actor.subject)
                await uow.audit.append("tool_rule.created", resource=str(rule_id), actor_type="user",
                                       detail={"name": clean.name, "effect": clean.effect, **self._by(actor, approved)})
                saved = await uow.tool_rules.get(rule_id)
        if pending is not None:
            raise pending
        assert saved is not None
        return SavedRule(saved, warnings)

    async def update(self, actor: Principal, rule_id: UUID, rule: ToolRule,
                     approved: ChangeRequest | None = None) -> SavedRule:
        actor.require(Perm.TOOL_RULES_MANAGE)
        saved: ToolRule | None = None
        async with self._scope(actor.tenant_id) as uow:
            before = _found(await uow.tool_rules.get(rule_id))
            clean, connection_id, warnings = await self._resolve(uow, rule)
            pending = await self._gate(uow, actor, approved, "update", str(rule_id), before.name,
                                       {"rule_id": str(rule_id), "rule": rule_to_dict(clean)},
                                       _rule_changes(before, clean))
            if pending is None:
                await uow.tool_rules.update(rule_id, clean, connection_id)
                await uow.audit.append("tool_rule.updated", resource=str(rule_id), actor_type="user",
                                       detail={"name": clean.name, "effect": clean.effect, "enabled": clean.enabled,
                                               **self._by(actor, approved)})
                saved = await uow.tool_rules.get(rule_id)
        if pending is not None:
            raise pending
        assert saved is not None
        return SavedRule(saved, warnings)

    async def delete(self, actor: Principal, rule_id: UUID, approved: ChangeRequest | None = None) -> None:
        actor.require(Perm.TOOL_RULES_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            rule = _found(await uow.tool_rules.get(rule_id))
            pending = await self._gate(uow, actor, approved, "delete", str(rule_id), rule.name,
                                       {"rule_id": str(rule_id)}, [change("rule", rule.name, "silinir")])
            if pending is None:
                await uow.tool_rules.delete(rule_id)
                await uow.audit.append("tool_rule.deleted", resource=str(rule_id), actor_type="user",
                                       detail={"name": rule.name, **self._by(actor, approved)})
        if pending is not None:
            raise pending

    async def reorder(self, actor: Principal, ids: list[UUID],
                      approved: ChangeRequest | None = None) -> list[ToolRule]:
        actor.require(Perm.TOOL_RULES_MANAGE)
        result: list[ToolRule] = []
        async with self._scope(actor.tenant_id) as uow:
            rules = await uow.tool_rules.list()
            current = {r.id for r in rules}
            if set(ids) != current or len(ids) != len(current):
                raise AppError("tool_rule_invalid", 422, "Sıra bütün kuralları bir kez içermeli")
            names = {r.id: r.name for r in rules}
            pending = await self._gate(uow, actor, approved, "reorder", "order", "Kural sırası",
                                       {"ids": [str(i) for i in ids]},
                                       [change("order", [r.name for r in rules], [names[i] for i in ids])])
            if pending is None:
                await uow.tool_rules.reorder(ids)
                await uow.audit.append("tool_rule.reordered", resource=None, actor_type="user",
                                       detail={"count": len(ids), **self._by(actor, approved)})
                result = await uow.tool_rules.list()
        if pending is not None:
            raise pending
        return result

    async def apply_change(self, actor: Principal, request: ChangeRequest) -> object:
        """Onaylanan kural isteği (ADR-052): istekteki işlem, dondurulmuş kural gövdesiyle."""
        p = request.payload
        match p.get("op"):
            case "create":
                return await self.create(actor, rule_from_dict(p["rule"]), approved=request)
            case "update":
                rid = UUID(p["rule_id"])
                return await self.update(actor, rid, rule_from_dict(p["rule"], rid), approved=request)
            case "delete":
                return await self.delete(actor, UUID(p["rule_id"]), approved=request)
            case "reorder":
                return await self.reorder(actor, [UUID(i) for i in p["ids"]], approved=request)
            case _:
                raise AppError("validation_error", 422, "Bilinmeyen kural işlemi")

    async def test(self, actor: Principal, connection: str, tool: str, arguments: dict[str, Any],
                   assistant: str = "", channel: str = "portal", draft: ToolRule | None = None) -> Verdict:
        """Kaydetmeden dene: kayıtlı kurallar (ve verilmişse düzenlenen taslak kural, sırası korunarak)."""
        actor.require(Perm.TOOL_RULES_MANAGE)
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
        return evaluate_rules(rules, connection, tool, arguments, assistant, channel, write=tool in conn.write_tools)


def _found(rule: ToolRule | None) -> ToolRule:
    if rule is None:
        raise AppError("not_found", 404, "Kural bulunamadı")
    return rule


def rule_to_dict(rule: ToolRule) -> dict[str, Any]:
    return {"name": rule.name, "connection": rule.connection, "tool": rule.tool,
            "conditions": [{"field": c.field, "op": c.op, "value": c.value} for c in rule.conditions],
            "effect": rule.effect, "message": rule.message, "assistants": list(rule.assistants),
            "channels": list(rule.channels), "enabled": rule.enabled,
            **({"approvers": list(rule.approvers)} if rule.approvers else {})}


def rule_from_dict(d: dict[str, Any], rule_id: UUID | None = None) -> ToolRule:
    return ToolRule(rule_id, d["name"], d["connection"], d["tool"],
                    tuple(Condition(c["field"], c["op"], c.get("value")) for c in d["conditions"]),
                    d["effect"], d.get("message", ""), tuple(d.get("assistants") or ()),
                    tuple(d.get("channels") or ()), bool(d.get("enabled", True)),
                    approvers=tuple(d.get("approvers") or ()))


def _rule_changes(before: ToolRule | None, after: ToolRule) -> list[dict[str, Any]]:
    old = rule_to_dict(before) if before else {}
    new = rule_to_dict(after)
    return [change(k, old.get(k, "—"), v) for k, v in new.items() if old.get(k) != v]

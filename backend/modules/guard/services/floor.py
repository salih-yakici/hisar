"""Kurum koruma tabanı (KS, T4): hiçbir profilde gevşetilemeyen kurallar; izle kipindeki profilde de uygulanır.
Herkes görür, yalnızca `platform.guardrails.floor` (varsayılan: kurum sahibi) değiştirir — profil düzenleyen tabanı
değiştiremez. Denetim kaydında yalnızca sayılar."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.guard.contract import Pack, Policy, Rules
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json, rules_to_json, validated_floor_rules
from modules.guard.ports import GuardScope
from modules.guard.services.profiles import audit_detail


@dataclass(frozen=True)
class Floor:
    rules: Rules
    updated_at: datetime | None          # None: kurum tabanı hiç kaydetmedi (kısıtsız)


class FloorService:
    def __init__(self, scope: GuardScope, pack: Pack) -> None:
        self._scope, self._pack = scope, pack

    async def get(self, actor: Principal) -> Floor:
        actor.require(Perm.GUARDRAILS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            stored = await uow.guard_floor.get()
        return Floor(floor_from_json(stored.rules), stored.updated_at) if stored else Floor(EMPTY_FLOOR, None)

    async def save(self, actor: Principal, rules: Rules, user_id: UUID | None) -> Floor:
        actor.require(Perm.GUARDRAILS_FLOOR)
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            rules = validated_floor_rules(rules, self._pack, limits[Limit.GUARDRAIL_RULES_PER_TENANT],
                                          limits[Limit.GUARD_TOPICS_PER_PROFILE])
            saved = await uow.guard_floor.save(rules_to_json(rules), user_id)
            detail = {k: v for k, v in audit_detail(actor, Policy(rules)).items() if k != "mode"}
            await uow.audit.append("guard.floor_updated", actor_type="user", user_id=user_id, detail=detail)
        return Floor(floor_from_json(saved.rules), saved.updated_at)

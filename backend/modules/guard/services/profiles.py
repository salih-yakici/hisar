"""Koruma profilleri (KS): kurum birden çok profil açar; varsayılan profil her zaman vardır (satırsız kurumda ilk
okumada paket varsayılanlarıyla, izle kipinde kurulur). Herkes görür (şeffaflık), `platform.guardrails.manage`
değiştirir. Kullanılan profil silinmez (studio `GuardProfileReferences`, aynı işlem); varsayılan profil silinmez.
Denetim kaydında kural değeri ve konu metni yok, yalnızca sayılar (ADR-019 madde 5)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.guard.contract import Pack, Policy, RuleAction
from modules.guard.domain.policy import (
    DEFAULT_PROFILE_NAME,
    clean_name,
    default_policy,
    policy_from_json,
    policy_to_json,
    validated_policy,
    with_pack,
)
from modules.guard.ports import GuardCheckUnit, GuardScope, GuardUnit, ProfileNameTakenError, ProfileRecord

NOT_FOUND = ("guard_profile_not_found", 404, "Koruma profili bulunamadı")
IDEMPOTENCY_SCOPE = "guard.profile_create"


@dataclass(frozen=True)
class Profile:
    id: UUID
    name: str
    is_default: bool
    policy: Policy
    created_at: datetime
    updated_at: datetime
    updated_by: UUID | None


def to_profile(r: ProfileRecord, pack: Pack) -> Profile:
    policy = policy_from_json(r.policy)
    return Profile(r.id, r.name, r.is_default, Policy(with_pack(policy.rules, pack), policy.mode, policy.refusal),
                   r.created_at, r.updated_at, r.updated_by)


def audit_detail(actor: Principal, policy: Policy) -> dict[str, object]:
    """Denetim kaydı ayrıntısı: kip ve sayılar (kural değeri, konu metni, ret cümlesi yazılmaz)."""
    rules = policy.rules
    return {"by": actor.subject, "mode": policy.mode.value,
            "categories": sum(a != RuleAction.OFF for side in (rules.input, rules.output) for a in side.values()),
            "entities": sum(r.enabled for r in rules.entities.values()), "custom_rules": len(rules.custom),
            "topics": len(rules.topics), "scan_output": rules.scan_output}


async def ensure_default(uow: GuardCheckUnit, pack: Pack) -> ProfileRecord:
    """Kurumun varsayılan profili; yoksa paket varsayılanlarıyla izle kipinde kurulur (bugün koruması yok, uygulanan
    bir şey değişmez). Eşzamanlı ilk okumada biri kurar, öteki kurulanı okur (çakışmada yazma atlanır)."""
    found = await uow.guard_profiles.get_default()
    if found is not None:
        return found
    created = await uow.guard_profiles.create_default(DEFAULT_PROFILE_NAME, policy_to_json(default_policy(pack)))
    found = created or await uow.guard_profiles.get_default()
    if found is None:                  # varsayılan değil ama aynı adlı profil var
        raise AppError("guard_profile_name_taken", 409, f"'{DEFAULT_PROFILE_NAME}' adlı bir profil var")
    return found


class ProfilesService:
    def __init__(self, scope: GuardScope, pack: Pack) -> None:
        self._scope, self._pack = scope, pack

    async def _validated(self, uow: GuardUnit, policy: Policy) -> Policy:
        limits = await uow.effective_limits()
        return validated_policy(policy, self._pack, limits[Limit.GUARDRAIL_RULES_PER_TENANT],
                                limits[Limit.GUARD_TOPICS_PER_PROFILE])

    async def _record(self, uow: GuardUnit, profile_id: UUID) -> ProfileRecord:
        found = await uow.guard_profiles.get(profile_id)
        if found is None:                  # başka kurumun profili de buraya düşer (RLS + tenant_id süzgeci): 404
            raise AppError(*NOT_FOUND)
        return found

    async def list(self, actor: Principal) -> list[Profile]:
        actor.require(Perm.GUARDRAILS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            await ensure_default(uow, self._pack)
            return [to_profile(r, self._pack) for r in await uow.guard_profiles.list()]

    async def get(self, actor: Principal, profile_id: UUID) -> Profile:
        actor.require(Perm.GUARDRAILS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            return to_profile(await self._record(uow, profile_id), self._pack)

    async def create(self, actor: Principal, name: str, policy: Policy, user_id: UUID | None,
                     idempotency_key: str | None = None) -> Profile:
        """`idempotency_key`: aynı anahtar ve gövdeyle tekrar yeni profil açmaz, ilkini döner (aynı işlemde)."""
        actor.require(Perm.GUARDRAILS_MANAGE)
        name = clean_name(name)
        async with self._scope(actor.tenant_id) as uow:
            if idempotency_key:
                fingerprint = canonical_digest({"name": name, "policy": policy_to_json(policy)})
                stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
                if stored is not None:
                    return to_profile(await self._record(uow, UUID(str(stored["id"]))), self._pack)
            await ensure_default(uow, self._pack)
            limit = (await uow.effective_limits())[Limit.GUARD_PROFILES_PER_TENANT]
            if await uow.guard_profiles.count() >= limit:
                raise AppError("guard_profile_limit_reached", 409, f"Profil sınırı ({limit}) dolu")
            policy = await self._validated(uow, policy)
            try:
                record = await uow.guard_profiles.create(name, policy_to_json(policy), is_default=False, actor=user_id)
            except ProfileNameTakenError:
                raise AppError("guard_profile_name_taken", 409, "Bu adla bir profil var") from None
            await uow.audit.append("guard.profile_created", resource=str(record.id), actor_type="user",
                                   user_id=user_id, detail=audit_detail(actor, policy))
            if idempotency_key:
                await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key, {"id": str(record.id)})
        return to_profile(record, self._pack)

    async def update(self, actor: Principal, profile_id: UUID, name: str, policy: Policy,
                     user_id: UUID | None) -> Profile:
        actor.require(Perm.GUARDRAILS_MANAGE)
        name = clean_name(name)
        async with self._scope(actor.tenant_id) as uow:
            await self._record(uow, profile_id)
            policy = await self._validated(uow, policy)
            try:
                record = await uow.guard_profiles.update(profile_id, name, policy_to_json(policy), user_id)
            except ProfileNameTakenError:
                raise AppError("guard_profile_name_taken", 409, "Bu adla bir profil var") from None
            if record is None:
                raise AppError(*NOT_FOUND)
            await uow.audit.append("guard.profile_updated", resource=str(profile_id), actor_type="user",
                                   user_id=user_id, detail=audit_detail(actor, policy))
        return to_profile(record, self._pack)

    async def set_default(self, actor: Principal, profile_id: UUID, user_id: UUID | None) -> Profile:
        actor.require(Perm.GUARDRAILS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            await self._record(uow, profile_id)
            await uow.guard_profiles.set_default(profile_id)
            record = await self._record(uow, profile_id)
            await uow.audit.append("guard.profile_updated", resource=str(profile_id), actor_type="user",
                                   user_id=user_id, detail={"by": actor.subject, "default": True})
        return to_profile(record, self._pack)

    async def delete(self, actor: Principal, profile_id: UUID, user_id: UUID | None) -> None:
        actor.require(Perm.GUARDRAILS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            record = await self._record(uow, profile_id)
            if record.is_default:
                raise AppError("guard_default_profile_locked", 409, "Varsayılan profil silinemez")
            used = await uow.guard_references.count(profile_id)
            if used:
                raise AppError("guard_profile_in_use", 409, f"Profili {used} asistan kullanıyor",
                               details=[{"field": "assistants", "issue": str(used)}])
            await uow.guard_profiles.delete(profile_id)
            await uow.audit.append("guard.profile_deleted", resource=str(profile_id), actor_type="user",
                                   user_id=user_id, detail={"by": actor.subject})

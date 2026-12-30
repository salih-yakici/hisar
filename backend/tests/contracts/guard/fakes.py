"""guard sözleşmesinin ve portlarının sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı —
kurum başına ayrık, tek varsayılan, ad büyük / küçük harf duyarsız tekil, etkinlik toplamı, profilin asistan bağı."""
from __future__ import annotations

from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from modules.guard.contract import Category, Pack, Side, evaluate_rules, masked_excerpt
from modules.guard.domain.engine import Judgement
from modules.guard.domain.floor import floor_semantic, storage_rules
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json, policy_from_json
from modules.guard.ports import (
    ActivityCount,
    FloorRecord,
    JudgeUnavailableError,
    ModelChange,
    ProfileNameTakenError,
    ProfileRecord,
)
from tests.contracts.platform.fakes.idempotency import FakeIdempotency


@dataclass
class GuardStore:
    profiles: dict[UUID, tuple[UUID, ProfileRecord]] = field(default_factory=dict)
    floors: dict[UUID, FloorRecord] = field(default_factory=dict)
    activity: Counter = field(default_factory=Counter)
    references: dict[tuple[UUID, UUID], int] = field(default_factory=dict)     # (kurum, profil) → asistan
    audit: list[tuple[UUID, str, str | None, dict]] = field(default_factory=list)
    models: list[ModelChange] = field(default_factory=list)
    idempotency: dict = field(default_factory=dict)        # FakeIdempotency'nin deposu (dünya gibi)


class FakeProfiles:
    def __init__(self, store: GuardStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    def _mine(self) -> list[ProfileRecord]:
        return [p for t, p in self._s.profiles.values() if t == self._t]

    def _taken(self, name: str, other: UUID | None = None) -> bool:
        return any(p.name.casefold() == name.casefold() and p.id != other for p in self._mine())

    async def list(self):
        return sorted(self._mine(), key=lambda p: (not p.is_default, p.name.casefold()))

    async def get(self, profile_id):
        return next((p for p in self._mine() if p.id == profile_id), None)

    async def get_default(self):
        return next((p for p in self._mine() if p.is_default), None)

    async def find(self, name):
        return next((p for p in self._mine() if p.name.casefold() == name.casefold()), None)

    async def exists(self, profile_id):
        return await self.get(profile_id) is not None

    async def count(self):
        return len(self._mine())

    async def create(self, name, policy, *, is_default, actor):
        if self._taken(name):
            raise ProfileNameTakenError(name)
        if is_default and await self.get_default():
            raise AssertionError("ikinci varsayılan (UNIQUE … WHERE is_default)")
        now = datetime.now(UTC)
        record = ProfileRecord(uuid4(), name, is_default, dict(policy), now, now, actor)
        self._s.profiles[record.id] = (self._t, record)
        return record

    async def create_default(self, name, policy):
        if self._taken(name) or await self.get_default():
            return None
        return await self.create(name, policy, is_default=True, actor=None)

    async def update(self, profile_id, name, policy, actor):
        old = await self.get(profile_id)
        if old is None:
            return None
        if self._taken(name, profile_id):
            raise ProfileNameTakenError(name)
        record = replace(old, name=name, policy=dict(policy), updated_by=actor, updated_at=datetime.now(UTC))
        self._s.profiles[profile_id] = (self._t, record)
        return record

    async def set_default(self, profile_id):
        if not await self.exists(profile_id):
            return False
        for p in self._mine():
            self._s.profiles[p.id] = (self._t, replace(p, is_default=p.id == profile_id))
        return True

    async def delete(self, profile_id):
        if not await self.exists(profile_id):
            return False
        del self._s.profiles[profile_id]
        return True


class FakeFloor:
    def __init__(self, store: GuardStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    async def get(self):
        return self._s.floors.get(self._t)

    async def save(self, rules, actor):
        current = self._s.floors.get(self._t)
        off = current.protection_off if current else False
        self._s.floors[self._t] = FloorRecord(dict(rules), datetime.now(UTC), actor, off)
        return self._s.floors[self._t]

    async def set_protection(self, *, off, empty_rules, actor):
        current = self._s.floors.get(self._t)
        if current is None:
            self._s.floors[self._t] = FloorRecord(dict(empty_rules), datetime.now(UTC), actor, off)
            return True
        if current.protection_off == off:
            return False
        self._s.floors[self._t] = replace(current, protection_off=off)
        return True


class FakeActivity:
    def __init__(self, store: GuardStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    async def add(self, keys):
        for k in keys:
            self._s.activity[(self._t, k)] += 1

    async def since(self, day):
        rows = [ActivityCount(k, n) for (t, k), n in self._s.activity.items() if t == self._t and k.day >= day]
        return sorted(rows, key=lambda r: (r.key.day, str(r.key.profile_id), r.key.source, r.key.side,
                                           r.key.rule_kind, r.key.rule, r.key.outcome))


class FakeGuardProfileRefs:
    """studio `GuardProfileReferences` sahtesi: (kurum, profil) → kullanan asistan."""

    def __init__(self, store: GuardStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    async def count(self, profile_id):
        return self._s.references.get((self._t, profile_id), 0)

    async def profile_ids(self):
        return {p for (t, p), n in self._s.references.items() if t == self._t and n}


class FakeAudit:
    def __init__(self, store: GuardStore, tenant: UUID) -> None:
        self._s, self._t = store, tenant

    async def append(self, action, resource=None, detail=None, actor_type="system", user_id=None):
        self._s.audit.append((self._t, action, resource, detail or {}))


class FakeGuardUnit:
    def __init__(self, store: GuardStore, tenant: UUID, limits) -> None:
        self.guard_profiles, self.guard_floor = FakeProfiles(store, tenant), FakeFloor(store, tenant)
        self.guard_activity, self.guard_references = FakeActivity(store, tenant), FakeGuardProfileRefs(store, tenant)
        self.audit, self._limits = FakeAudit(store, tenant), limits
        self.idempotency = FakeIdempotency(store, tenant)

    async def effective_limits(self):
        return self._limits


def fake_scope(store: GuardStore, limits):
    @asynccontextmanager
    async def scope(tenant: UUID):
        yield FakeGuardUnit(store, tenant, limits)
    return scope


class FakeGuardProfiles:
    """guard `GuardProfiles` (dar okuma) sahtesi."""

    def __init__(self, store: GuardStore) -> None:
        self._s = store

    async def exists(self, tenant_id, profile_id):
        found = self._s.profiles.get(profile_id)
        return found is not None and found[0] == tenant_id

    async def floor_semantic(self, tenant_id) -> frozenset[Category]:
        stored = self._s.floors.get(tenant_id)
        return floor_semantic(floor_from_json(stored.rules)) if stored else frozenset()


class FakeTenantMasking:
    """guard `TenantMasking` sahtesi: varsayılan profil ∪ taban, MASKE kipinde."""

    def __init__(self, store: GuardStore, pack: Pack) -> None:
        self._s, self._pack = store, pack

    async def masker(self, tenant_id):
        rules = self._rules(tenant_id)
        return lambda text, limit: evaluate_rules(rules, self._pack, text[:limit], Side.INPUT).text[:limit]

    async def excerpter(self, tenant_id):
        rules = self._rules(tenant_id)
        return lambda text, limit: masked_excerpt(rules, self._pack, text, limit)

    def _rules(self, tenant_id):
        profile = next((p for t, p in self._s.profiles.values() if t == tenant_id and p.is_default), None)
        floor = self._s.floors.get(tenant_id)
        return storage_rules(policy_from_json(profile.policy).rules if profile else None,
                             floor_from_json(floor.rules) if floor else EMPTY_FLOOR, self._pack)


class FakeJudge:
    """Yargıç sahtesi: çağrıları kaydeder; `found` döner ya da `fail` nedeniyle erişilemez."""

    def __init__(self, found: Judgement | None = None, fail: str | None = None) -> None:
        self.found, self.fail = found or Judgement(frozenset(), frozenset()), fail
        self.calls: list[dict] = []

    async def judge(self, tenant_id, side, text, context, categories, topics):
        self.calls.append({"tenant": tenant_id, "side": side, "text": text, "categories": categories,
                           "topics": tuple(t.id for t in topics)})
        if self.fail:
            raise JudgeUnavailableError(self.fail)
        return self.found

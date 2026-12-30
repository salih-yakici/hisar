"""Saklama maskesi (KS; ADR-033 / ADR-036): kurumun varsayılan profili ∪ tabanı, paketteki bütün varlıklar ve özel
kurallar MASKE kipinde, süreç içi kural motoruyla (`evaluate_rules`) — Koruma Servisi düşse de çalışır. Metin
loglanmaz. İki giriş:

- `StorageMasker.masker(tenant_id)` (guard `TenantMasking`): kendi kiracı işlemini açar (voice, adım 18).
- `StorageUnitMasker.for_tenant(uow)` (conversations `StorageMasker`, platform `TextMasker`; adım 17): kuralları
  çağıranın açık işleminde okur — aynı işlemde yazılan kural geçerli. `uow` guard tablolarını taşır
  (`guard_profiles`, `guard_floor`; bileşimin kiracı işlemi).
"""
from __future__ import annotations

from functools import partial
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.contract import Excerpter, Masker, Pack, Rules, Side, evaluate_rules, masked_excerpt
from modules.guard.domain.floor import storage_rules
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json, policy_from_json
from modules.guard.ports import FloorRecord, GuardFloorRepository, GuardProfileRepository, ProfileRecord


def _rules(profile: ProfileRecord | None, floor: FloorRecord | None, pack: Pack) -> Rules:
    return storage_rules(policy_from_json(profile.policy).rules if profile else None,
                         floor_from_json(floor.rules) if floor else EMPTY_FLOOR, pack)


def masker_for(profile: ProfileRecord | None, floor: FloorRecord | None, pack: Pack) -> Masker:
    rules = _rules(profile, floor, pack)

    def mask(text: str, limit: int) -> str:
        return evaluate_rules(rules, pack, text[:limit], Side.INPUT).text[:limit]
    return mask


async def _read(profiles: GuardProfileRepository, floor: GuardFloorRepository,
                pack: Pack) -> Masker:
    return masker_for(await profiles.get_default(), await floor.get(), pack)


class StorageMasker:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], pack: Pack) -> None:
        self._sessions, self._pack = sessions, pack

    async def masker(self, tenant_id: UUID) -> Masker:
        async with tenant_session(self._sessions, tenant_id) as s:
            return await _read(PgProfileRepository(s, tenant_id), PgFloorRepository(s, tenant_id), self._pack)

    async def excerpter(self, tenant_id: UUID) -> Excerpter:
        """Koşu ayrıntısı (guard `TenantExcerpts`, KAY)."""
        async with tenant_session(self._sessions, tenant_id) as s:
            rules = _rules(await PgProfileRepository(s, tenant_id).get_default(),
                           await PgFloorRepository(s, tenant_id).get(), self._pack)
        return partial(masked_excerpt, rules, self._pack)


class StorageUnitMasker:
    def __init__(self, pack: Pack) -> None:
        self._pack = pack

    async def for_tenant(self, uow: Any) -> Masker:
        return await _read(uow.guard_profiles, uow.guard_floor, self._pack)

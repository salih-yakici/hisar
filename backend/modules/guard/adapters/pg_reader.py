"""guard sözleşmesinin dar okuması `GuardProfiles` (KS): studio asistan kaydında aynı işlemde (bileşim aynı oturumu
verir). RLS + açık tenant_id; başka kurumun profili yok sayılır."""
from __future__ import annotations

from uuid import UUID

from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.contract import Category
from modules.guard.domain.floor import floor_semantic
from modules.guard.domain.policy import floor_from_json


class PgGuardProfiles:
    def __init__(self, profiles: PgProfileRepository, floors: PgFloorRepository, tenant_id: UUID) -> None:
        self._profiles, self._floors, self._t = profiles, floors, tenant_id

    async def exists(self, tenant_id: UUID, profile_id: UUID) -> bool:
        return tenant_id == self._t and await self._profiles.exists(profile_id)

    async def floor_semantic(self, tenant_id: UUID) -> frozenset[Category]:
        if tenant_id != self._t:
            return frozenset()
        stored = await self._floors.get()
        return floor_semantic(floor_from_json(stored.rules)) if stored else frozenset()

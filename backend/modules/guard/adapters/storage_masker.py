"""`TenantMasking`'in Postgres uygulaması (KS): kurumun varsayılan profili ve tabanı kendi işleminde okunur, saklama
maskesi süreç içi kural motoruyla (`evaluate_rules`) kurulur — Koruma Servisi düşse de çalışır. Metin loglanmaz."""
from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.contract import Masker, Pack, Side, evaluate_rules
from modules.guard.domain.floor import storage_rules
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json, policy_from_json


class StorageMasker:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], pack: Pack) -> None:
        self._sessions, self._pack = sessions, pack

    async def masker(self, tenant_id: UUID) -> Masker:
        async with tenant_session(self._sessions, tenant_id) as s:
            profile = await PgProfileRepository(s, tenant_id).get_default()
            floor = await PgFloorRepository(s, tenant_id).get()
        rules = storage_rules(policy_from_json(profile.policy).rules if profile else None,
                              floor_from_json(floor.rules) if floor else EMPTY_FLOOR, self._pack)
        pack = self._pack

        def mask(text: str, limit: int) -> str:
            return evaluate_rules(rules, pack, text[:limit], Side.INPUT).text[:limit]
        return mask

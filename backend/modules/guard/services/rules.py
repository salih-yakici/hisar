"""Profil + taban yükleme (KS › Geçit akışı 2; geçit ve denetim).

- Profil ve taban `PROFILE_CACHE_S` önbellekte (kurum, profil) başına; değişiklik en geç bu kadar sonra geçerli.
  Kurum anahtarı (`disabled`, `guard_floors.protection_off`, KYR) taban satırıyla aynı okumada ve aynı önbellekte:
  açılınca koruma en geç `PROFILE_CACHE_S` sonra geri gelir.
- Belirteçteki profil silinmişse (yarış durumu; sallanan bağ portalın bütünlük görünümünde sayılır) ya da kurumda
  görünmüyorsa kurum varsayılanı. Başka kurumun profili
  RLS + `tenant_id` süzgeciyle silinmişten ayırt edilemez; o kurumun kuralı hiçbir zaman dönmez.
- Kural değerleri gizli olabilir: log, metrik, DBOS yok (ADR-019 madde 5).
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from modules.guard.contract import Pack, Policy, Rules
from modules.guard.domain.expiring import ExpiringCache
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json
from modules.guard.ports import GuardCheckScope
from modules.guard.services.profiles import ensure_default, to_profile

PROFILE_CACHE_S = 10             # ürün sabiti (docs/05): profil / taban değişikliği geçide en geç bu kadar sonra yansır


@dataclass(frozen=True)
class LoadedPolicy:
    policy: Policy
    profile_id: UUID
    floor: Rules
    disabled: bool               # kurum "Korumayı tamamen kapat" dedi: geçitte hiçbir koruma çalışmaz


class PolicyLoader:
    def __init__(self, scope: GuardCheckScope, pack: Pack, clock: Callable[[], float] = time.monotonic) -> None:
        self._scope, self._pack = scope, pack
        self._cache: ExpiringCache[tuple[UUID, UUID | None], LoadedPolicy] = ExpiringCache(PROFILE_CACHE_S, clock)

    async def load(self, tenant_id: UUID, profile_id: UUID | None) -> LoadedPolicy:
        """`profile_id` None ya da bulunamazsa kurum varsayılanı."""
        key = (tenant_id, profile_id)
        if (cached := self._cache.get(key)) is not None:
            return cached[0]
        async with self._scope(tenant_id) as uow:
            record = await uow.guard_profiles.get(profile_id) if profile_id is not None else None
            record = record or await ensure_default(uow, self._pack)
            stored = await uow.guard_floor.get()
        profile = to_profile(record, self._pack)
        loaded = LoadedPolicy(profile.policy, profile.id, floor_from_json(stored.rules) if stored else EMPTY_FLOOR,
                              stored.protection_off if stored else False)
        self._cache.put(key, loaded)
        return loaded

"""`GuardRules`'un HTTP uygulaması (B3; adım 13a'nın tükettiği): agent-service / runs-worker → guard-service
`GET /internal/rules`. Kurum, profil ve anlamsal anahtar çağıranın kasada imzalı koruma belirtecinden
(`aud = guard-service`, iddialar `profile`, `semantic`); yanıt
`RULES_CACHE_S` önbellekte (kurum, profil, anlamsal). Yanıt ve önbellek log, metrik ve DBOS'a girmez: kural değeri
gizli olabilir (ADR-019 madde 5)."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Mapping
from uuid import UUID

from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.job_token import Claim
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import GuardServiceUnavailableError, RuleSnapshot
from modules.guard.domain.expiring import ExpiringCache
from modules.guard.domain.wire import snapshot_from_json

RULES_CACHE_S = 10               # guard-service'in profil önbelleğiyle aynı (PROFILE_CACHE_S)
# (kurum, iddialar) → imzalı koruma belirteci (`JobTokens.for_tenant`)
TokenFor = Callable[[UUID, Mapping[str, Claim]], Awaitable[str]]


class HttpGuardRules:
    def __init__(self, transport: HttpGuardTransport, token_for: TokenFor,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._t, self._token_for = transport, token_for
        self._cache: ExpiringCache[tuple[UUID, UUID | None, bool], RuleSnapshot] = ExpiringCache(RULES_CACHE_S, clock)

    async def rules(self, tenant_id: UUID, profile_id: UUID | None, *, semantic: bool) -> RuleSnapshot:
        key = (tenant_id, profile_id, semantic)
        if (cached := self._cache.get(key)) is not None:
            return cached[0]
        claims: dict[str, Claim] = {"semantic": semantic} | ({"profile": str(profile_id)} if profile_id else {})
        data = await self._t.request("GET", "/internal/rules",
                                     headers={GUARD_TOKEN_HEADER: await self._token_for(tenant_id, claims)})
        try:
            snapshot = snapshot_from_json(data)
        except ValueError:
            raise GuardServiceUnavailableError("guard-service yanıtı okunamadı") from None
        self._cache.put(key, snapshot)
        return snapshot

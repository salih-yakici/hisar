"""Koruma uzlaştırıcısı (KR, ADR-019 eki): kayıtlı ayarlar tek kaynak, LiteLLM ona çekilir.

Zamanlanmış iş (portal-api, 10 dk) ve `make guardrails-sync`. Etkin kurumun kayıtlı ve etkin koruması geçidin
belleğinde yüklü değilse yeniden uygulanır; hâlâ yüklü değilse gösterge `hisar_guardrails_not_loaded` (alarm
`GuardrailsNotLoaded`). Etkin olmayan (askıda, reddedilmiş, başvuruda) ya da veritabanında olmayan kurumların
koruyucuları silinir: geçidin geri çağrı sınırı dolmasın, yeniden etkinleşen kurum kayıtlı ayardan geri alır.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from hisar_core.errors import AppError
from modules.guard.contract import Pack
from modules.platform.contract import TenantStatus, litellm_guardrails
from modules.platform.ports import GuardrailGateway, PlatformScope, TenantDirectory

log = logging.getLogger("hisar.platform")


@dataclass(frozen=True)
class GuardrailSync:
    applied: int        # yeniden uygulanan kurum
    removed: int        # koruyucusu silinen kurum
    not_loaded: int     # uygulamaya rağmen yüklenmeyen (korumasız) kurum


class GuardrailReconciler:
    def __init__(self, directory: TenantDirectory, scope: PlatformScope, gateway: GuardrailGateway, pack: Pack,
                 observe: Callable[[int], None] = lambda not_loaded: None) -> None:
        self._directory, self._scope, self._gateway, self._pack = directory, scope, gateway, pack
        self._observe = observe

    async def sync(self) -> int:
        """Zamanlanmış iş (`hisar_core.jobs.Schedule`): DBOS'a yalnızca sayı yazılır — değişiklik sayısı."""
        done = await self.run()
        return done.applied + done.removed

    async def run(self) -> GuardrailSync:
        tenant_ids = await self._directory.tenant_ids()
        present = await self._gateway.tenants()
        applied = removed = not_loaded = 0
        for tenant_id in tenant_ids:
            async with self._scope(tenant_id) as uow:
                tenant, team, stored = await uow.tenants.get(), await uow.tenants.litellm_team(), \
                    await uow.guardrails.get()
            slug = tenant.slug if tenant is not None and tenant.status is TenantStatus.ACTIVE and team is not None \
                else None
            desired = litellm_guardrails(stored[0].with_pack(self._pack), self._pack) if slug and stored else {}
            wanted = sorted(suffix for suffix, params in desired.items() if params is not None)
            if not wanted or slug is None:
                if tenant_id in present:
                    await self._gateway.remove(tenant_id)
                    removed += 1
                continue
            if not await self._gateway.missing(tenant_id, wanted):
                continue
            try:
                await self._gateway.apply(tenant_id, slug, desired)
                applied += 1
            except AppError as exc:
                not_loaded += 1
                log.warning("platform.guardrails_not_loaded", extra={"tenant_id": str(tenant_id), "code": exc.code})
        for tenant_id in present - set(tenant_ids):
            await self._gateway.remove(tenant_id)
            removed += 1
        self._observe(not_loaded)
        if applied or removed:
            log.info("platform.guardrails_reconciled", extra={"applied": applied, "removed": removed})
        return GuardrailSync(applied, removed, not_loaded)

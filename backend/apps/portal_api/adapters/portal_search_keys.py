"""`SearchKeys`'in portal uygulaması (knowledge, M2 adım 5): "Arama dene"nin sorgu gömmesi kurumun kısa ömürlü çağrı
anahtarıyla (platform `CallKeys`; portal sohbetiyle aynı anahtar, kullanıcı + grup kümesi başına). Harcama kurumun
takımına yazılır; sistem anahtarı kullanılmaz (K7a)."""
from __future__ import annotations

from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.platform.contract import CallKeys, current_tenant


class PortalSearchKeys:
    def __init__(self, scope: PgTenantScope, keys: CallKeys) -> None:
        self._scope, self._keys = scope, keys

    async def key(self, actor: Principal, groups: tuple[str, ...]) -> str:
        async with self._scope(actor.tenant_id) as uow:
            tenant, team = await current_tenant(uow.tenants), await uow.tenants.litellm_team()
        if team is None:
            raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
        return await self._keys.key(actor.tenant_id, team, tenant.slug, actor.subject, groups)

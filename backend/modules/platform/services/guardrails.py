from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.guard.contract import Pack
from modules.platform.contract import GuardrailSettings, Preview, current_tenant, litellm_guardrails, preview
from modules.platform.ports import GuardrailGateway, PlatformScope


@dataclass(frozen=True)
class GuardrailState:
    settings: GuardrailSettings
    applied_at: datetime | None       # None: hiç kaydedilmedi (varsayılanlar, kapalı)
    max_rules: int


class GuardrailsService:
    """Koruma kuralları (docs/03, ADR-019). Herkes görür (şeffaflık); owner/admin değiştirir.
    Kaydetme önce LiteLLM'e uygular, sonra tabloya yazar: uygulanamazsa işlem geri alınır."""

    def __init__(self, scope: PlatformScope, gateway: GuardrailGateway, pack: Pack) -> None:
        self._scope, self._gateway, self._pack = scope, gateway, pack

    @property
    def pack(self) -> Pack:
        return self._pack

    async def get(self, actor: Principal) -> GuardrailState:
        async with self._scope(actor.tenant_id) as uow:
            stored = await uow.guardrails.get()
            max_rules = (await uow.effective_limits())[Limit.GUARDRAIL_RULES_PER_TENANT]
        if stored is None:
            return GuardrailState(GuardrailSettings.defaults(self._pack), None, max_rules)
        return GuardrailState(stored[0].with_pack(self._pack), stored[1], max_rules)

    async def save(self, actor: Principal, settings: GuardrailSettings, user_id: UUID | None) -> GuardrailState:
        actor.require(Perm.GUARDRAILS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            max_rules = (await uow.effective_limits())[Limit.GUARDRAIL_RULES_PER_TENANT]
            settings = settings.validated(self._pack, max_rules)
            tenant, team = await current_tenant(uow.tenants), await uow.tenants.litellm_team()
            if team is None:
                raise AppError("tenant_not_active", 403, "Kurum hesabı henüz hazır değil")
            await self._gateway.apply(actor.tenant_id, tenant.slug, litellm_guardrails(settings, self._pack))
            applied_at = await uow.guardrails.save(settings, self._pack.version, user_id)
            # Kural değerleri (gizli proje adı olabilir) denetim kaydına yazılmaz; yalnızca sayılar
            await uow.audit.append("guardrails.updated", actor_type="user", user_id=user_id, detail={
                "by": actor.subject, "enabled": settings.enabled,
                "entities": sorted(k for k, r in settings.entities.items() if r.enabled),
                "custom_rules": len(settings.custom), "scan_output": settings.scan_output})
        return GuardrailState(settings, applied_at, max_rules)

    async def preview(self, actor: Principal, settings: GuardrailSettings, text: str) -> Preview:
        """Kaydedilmemiş ayarlarla "metni dene" (owner/admin); metin saklanmaz, loglanmaz."""
        actor.require(Perm.GUARDRAILS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            max_rules = (await uow.effective_limits())[Limit.GUARDRAIL_RULES_PER_TENANT]
        return preview(settings.validated(self._pack, max_rules), self._pack, text)

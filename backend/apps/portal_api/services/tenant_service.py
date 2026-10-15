from collections.abc import Mapping
from dataclasses import dataclass

from apps.portal_api.domain.tenant import Tenant
from apps.portal_api.ports import TenantScope
from hisar_core.identity import Principal
from hisar_core.limits import Limit


@dataclass(frozen=True)
class TenantView:
    tenant: Tenant
    limits: Mapping[Limit, int]
    question_insights: bool = False      # ADR-033: açıksa sohbette çalışana not gösterilir
    general_assistant: bool = True       # ADR-037: Sohbet ekranında genel asistan seçilebilir mi


class TenantService:
    def __init__(self, scope: TenantScope) -> None:
        self._scope = scope

    async def me(self, principal: Principal) -> TenantView:
        async with self._scope(principal.tenant_id) as uow:
            tenant = await uow.tenants.get()
            limits = await uow.effective_limits()
            questions = await uow.questions.enabled()
            general = (await uow.general_assistant.get()).enabled
        assert tenant is not None  # AccessService etkin kiracıyı zaten doğruladı
        return TenantView(tenant, limits, questions, general)

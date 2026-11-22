from collections.abc import Mapping
from dataclasses import dataclass
from uuid import uuid4

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import Tenant, TenantTimezoneChanged
from modules.platform.domain.timezones import clean_timezone
from modules.platform.ports import PlatformScope


@dataclass(frozen=True)
class TenantView:
    tenant: Tenant
    limits: Mapping[Limit, int]
    question_insights: bool = False      # ADR-033: açıksa sohbette çalışana not gösterilir
    general_assistant: bool = True       # ADR-037: Sohbet ekranında genel asistan seçilebilir mi
    timezone: str = ""                   # kurumun saat dilimi (IANA; ayarlanmamışsa kurulum varsayılanı, DZ3 A5)


class TenantService:
    def __init__(self, scope: PlatformScope) -> None:
        self._scope = scope

    async def me(self, principal: Principal) -> TenantView:
        async with self._scope(principal.tenant_id) as uow:
            tenant = await uow.tenants.get()
            limits = await uow.effective_limits()
            questions = await uow.questions.enabled()
            general = (await uow.general_assistant.get()).enabled
            timezone = await uow.tenants.timezone()
        assert tenant is not None  # AccessService etkin kiracıyı zaten doğruladı
        return TenantView(tenant, limits, questions, general, timezone)

    async def set_timezone(self, principal: Principal, raw: str | None) -> str:
        """Kurumun saat dilimi (DZ3 A5); boş → kurulum varsayılanı. Değişince denetim kaydı ve olay: görevlerin cron
        kayıtları yeni dilimle yeniden kurulur (harness); günlük kota ve aylık bütçe değerlendirme anındaki dilimle
        hesaplandığından değişiklik bir sonraki sınırdan etkili (docs/11). Etkin dilimi döner."""
        principal.require(Perm.SETTINGS_MANAGE)
        name = clean_timezone(raw)
        async with self._scope(principal.tenant_id) as uow:
            before = await uow.tenants.timezone()
            await uow.tenants.set_timezone(name)
            after = await uow.tenants.timezone()
            if after != before:
                await uow.audit.append("tenant.timezone_changed", resource=str(principal.tenant_id),
                                       actor_type="user",
                                       detail={"by": principal.subject, "from": before, "to": after})
                await uow.events.publish(TenantTimezoneChanged(principal.tenant_id, uuid4().hex))
        return after

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import uuid4

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import Tenant, TenantTimezoneChanged
from modules.platform.domain.timezones import clean_timezone
from modules.platform.ports import PlatformScope
from modules.studio.contract import GeneralSetupState


@dataclass(frozen=True)
class TenantView:
    tenant: Tenant
    limits: Mapping[Limit, int]
    question_insights: bool = False      # ADR-033: açıksa sohbette çalışana not gösterilir
    general_assistant: bool = True       # ADR-037: Sohbet ekranında genel asistan seçilebilir mi
    timezone: str = ""                   # kurumun saat dilimi (IANA; ayarlanmamışsa kurulum varsayılanı, DZ3 A5)
    setup_state: GeneralSetupState | None = None      # kurumun ilk kurulumu (IKK): portal ekranının akışı
    general_assistant_name: str | None = None         # boş: "Genel asistan"
    general_assistant_avatar: str | None = None
    logo: str | None = None                           # logonun sürümü; boş: logo yok
    run_detail: bool = False             # KAY (ADR-112): koşu ayrıntısı kaydediliyor; sohbette çalışana not


class TenantService:
    def __init__(self, scope: PlatformScope, *, run_detail_installed: bool = False) -> None:
        """`run_detail_installed`: kurulum anahtarı (`RUN_DETAIL_ENABLED`, KAY); kapalıyken kurum açsa da kayıt yok."""
        self._scope, self._run_detail_installed = scope, run_detail_installed

    async def me(self, principal: Principal) -> TenantView:
        async with self._scope(principal.tenant_id) as uow:
            tenant = await uow.tenants.get()
            limits = await uow.effective_limits()
            questions = await uow.questions.enabled()
            general = await uow.general_assistant.get()
            timezone = await uow.tenants.timezone()
            logo = await uow.tenant_logo.version()
        assert tenant is not None  # AccessService etkin kiracıyı zaten doğruladı
        return TenantView(tenant, limits, questions, general.enabled, timezone, general.setup_state,
                          general.name, general.avatar, logo,
                          run_detail=self._run_detail_installed and limits[Limit.RUN_DETAIL_ALLOWED] == 1)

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

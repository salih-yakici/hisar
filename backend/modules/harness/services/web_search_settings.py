"""Kurumun web araması ayarı (WA, ADR-107 Karar 1): açma / kapama kurumun kararıdır, varsayılan kapalı. Görev ayarları
ve kişi bütçesiyle aynı mekanizma (`TaskLimitsService`, `WEB_GROUPS`): değer kısıt satırında, değişiklik "kurum:"
izli `limit.changed` olarak `audit_log`'da, izin `harness.tasks.limits`. Aylık sınır operatörün: kurum görür."""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.harness.services.task_limits import TaskLimitsService


@dataclass(frozen=True)
class WebSearchSettings:
    allowed: bool                 # kurum açmış mı (`web_search_allowed`)
    editable: bool                # bu kişi değiştirebilir mi
    set_by: str | None            # tenant | None (varsayılan); operatör bu değeri değiştiremez
    monthly_limit: int            # kurumun aylık web araması sınırı (operatörün; 0 = sınırsız)


class WebSearchSettingsService:
    def __init__(self, limits: TaskLimitsService) -> None:
        """`limits`: `TaskLimitsService(scope, WEB_GROUPS, WEB_PLATFORM, count_autonomous=False)`."""
        self._limits = limits

    async def view(self, actor: Principal) -> WebSearchSettings:
        """Asistan düzenleyen okur (sihirbazdaki "kurum kapalı" notu); yeni izin yok."""
        actor.require(Perm.ASSISTANTS_VIEW)
        return await self._read(actor)

    async def set(self, actor: Principal, *, allowed: bool, reason: str | None) -> WebSearchSettings:
        """Yalnızca `harness.tasks.limits` izinli kişi (varsayılan kurum sahibi); her değişiklik denetimde."""
        await self._limits.change(actor, Limit.WEB_SEARCH_ALLOWED.value, int(allowed), reason)
        return await self._read(actor)

    async def _read(self, actor: Principal) -> WebSearchSettings:
        rows, _ = await self._limits.view(actor)
        by_key = {r.key: r for r in rows}
        flag, monthly = by_key[Limit.WEB_SEARCH_ALLOWED.value], by_key[Limit.WEB_SEARCHES_PER_MONTH.value]
        return WebSearchSettings(bool(flag.value), flag.editable, flag.set_by, monthly.value)

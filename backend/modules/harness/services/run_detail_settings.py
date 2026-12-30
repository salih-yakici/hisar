"""Kurumun koşu ayrıntısı ayarı (KAY, ADR-112): kaydı açma / kapama ve saklama süresi kurumun kararıdır
(`TENANT_DECIDED`; operatör değiştiremez), izin `analytics.run_detail.settings`. Bu izin ayrıntının içeriğini
göstermez. Değer kısıt satırında; her değişiklik "kurum:" izli `limit.changed` olarak aynı işlemde `audit_log`'da.
Kurulum anahtarı kapalıyken (`RUN_DETAIL_ENABLED`) kayıt açılamaz; kapatmak ve süreyi değiştirmek serbest."""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit, LimitsService, tenant_trace
from hisar_core.limits.catalog import BOUNDS
from hisar_core.permissions import Perm
from modules.harness.ports import TaskScope

RETENTION_MIN, RETENTION_MAX = BOUNDS[Limit.RUN_DETAIL_RETENTION_DAYS]


@dataclass(frozen=True)
class RunDetailSettings:
    allowed: bool                 # kurum açmış mı (`run_detail_allowed`)
    retention_days: int
    retention_min: int = RETENTION_MIN
    retention_max: int = RETENTION_MAX


class RunDetailSettingsService:
    def __init__(self, scope: TaskScope, *, installed: bool) -> None:
        """`installed`: kurulum anahtarı (`RUN_DETAIL_ENABLED`)."""
        self._scope, self._installed = scope, installed

    async def view(self, actor: Principal) -> RunDetailSettings:
        actor.require(Perm.RUN_DETAIL_SETTINGS)
        async with self._scope(actor.tenant_id) as uow:
            return await _read(uow.limits, actor)

    async def set(self, actor: Principal, *, allowed: bool, retention_days: int,
                  reason: str | None) -> RunDetailSettings:
        """Yalnızca değişen değer yazılır (denetimde boş kayıt yok)."""
        actor.require(Perm.RUN_DETAIL_SETTINGS)
        by, why = tenant_trace(actor.subject, reason)
        async with self._scope(actor.tenant_id) as uow:
            before = await _read(uow.limits, actor)
            if allowed and not before.allowed and not self._installed:
                raise AppError("run_detail_disabled", 409, "Koşu ayrıntısı kaydı bu kurulumda kapalı")
            for limit, old, new in ((Limit.RUN_DETAIL_ALLOWED, int(before.allowed), int(allowed)),
                                    (Limit.RUN_DETAIL_RETENTION_DAYS, before.retention_days, retention_days)):
                if new != old:
                    await uow.limits.change(actor.tenant_id, limit, new, by, why, within_bounds=True)
            return await _read(uow.limits, actor)


async def _read(limits: LimitsService, actor: Principal) -> RunDetailSettings:
    return RunDetailSettings(await limits.get(actor.tenant_id, Limit.RUN_DETAIL_ALLOWED) == 1,
                             await limits.get(actor.tenant_id, Limit.RUN_DETAIL_RETENTION_DAYS))

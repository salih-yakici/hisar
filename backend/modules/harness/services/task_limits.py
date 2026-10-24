"""Kurumun görev ayarları (OT O4 §10, ADR-076 eki; TL K1–K2): kurum sahibi kademe 3–4 eşiklerini ve korumaları
portaldan değiştirir — platform aralığı (`BOUNDS`) içinde, iki kat kuralı olmadan; kapasite, onay süresi ve platform
kararları operatörde kalır (görünür, değiştirilemez). Aynı kısıt satırı: son yazan geçerli, geçmişte kimin koyduğu
(`kurum:` öneki). Gerekçe isteğe bağlı; değişiklik her zaman denetimde (eski → yeni, kim, ne zaman)."""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.errors import AppError
from hisar_core.identity import Principal, Role
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from modules.harness.domain.task_limits import PLATFORM, TENANT_ACTOR, TENANT_EDITABLE, TENANT_GROUPS, group_of
from modules.harness.domain.tasks import AUTONOMOUS
from modules.harness.ports import TaskScope

HISTORY = 500
DEFAULT_REASON = "kurum ayarı"


@dataclass(frozen=True)
class TaskLimitRow:
    key: str
    group: str                 # level3 | level4 | guard | email | platform
    value: int
    default: int
    min: int | None
    max: int | None
    editable: bool
    set_by: str | None         # tenant | operator | None (varsayılan)


class TaskLimitsService:
    def __init__(self, scope: TaskScope) -> None:
        self._scope = scope

    async def view(self, actor: Principal) -> tuple[list[TaskLimitRow], int]:
        """(satırlar, kademe 3–4'teki görev sayısı — eşik sıkılaşınca tetikte inebilecekler). Herkes okur, yalnızca
        owner değiştirir."""
        async with self._scope(actor.tenant_id) as uow:
            effective = await uow.limits.effective(actor.tenant_id)
            overrides = await uow.limits.overrides(actor.tenant_id)
            history = await uow.limit_history.recent(HISTORY)
            autonomous = sum(1 for t in await uow.tasks.all() if t.level >= AUTONOMOUS)
            last_by = {}
            for h in history:                        # en yeni önce: anahtarın son değişikliği
                last_by.setdefault(h["key"], str((h.get("detail") or {}).get("by") or ""))
            rows = [TaskLimitRow(k.value, group_of(k), effective[k], uow.limits.default(k),
                                 BOUNDS[k][0] if k in BOUNDS else None, BOUNDS[k][1] if k in BOUNDS else None,
                                 actor.role == Role.OWNER and k in TENANT_EDITABLE,
                                 None if k not in overrides else
                                 "tenant" if last_by.get(k.value, "").startswith(TENANT_ACTOR) else "operator")
                    for k in [*(k for keys in TENANT_GROUPS.values() for k in keys), *PLATFORM]]
        return rows, autonomous

    async def change(self, actor: Principal, key: str, value: int, reason: str | None) -> None:
        limit = self._editable(actor, key)
        async with self._scope(actor.tenant_id) as uow:
            await uow.limits.change(actor.tenant_id, limit, value, TENANT_ACTOR + actor.subject,
                                    (reason or "").strip()[:300] or DEFAULT_REASON, within_bounds=True)

    async def reset(self, actor: Principal, key: str, reason: str | None) -> None:
        """Varsayılana dön — yalnızca kurumun koyduğu değer (operatörünkini operatör kaldırır)."""
        limit = self._editable(actor, key)
        async with self._scope(actor.tenant_id) as uow:
            history = await uow.limit_history.recent(HISTORY)
            last = next((h for h in history if h["key"] == limit.value), None)
            if last is not None and not str((last.get("detail") or {}).get("by") or "").startswith(TENANT_ACTOR):
                raise AppError("forbidden", 403, "Bu değeri operatör koydu; varsayılana operatör döndürür")
            await uow.limits.reset(actor.tenant_id, limit, TENANT_ACTOR + actor.subject,
                                   (reason or "").strip()[:300] or DEFAULT_REASON)

    @staticmethod
    def _editable(actor: Principal, key: str) -> Limit:
        actor.require_role(Role.OWNER)
        try:
            limit = Limit(key)
        except ValueError:
            raise AppError("not_found", 404, "Bilinmeyen ayar") from None
        if limit not in TENANT_EDITABLE:
            raise AppError("forbidden", 403, "Bu ayarı operatör değiştirir")
        return limit

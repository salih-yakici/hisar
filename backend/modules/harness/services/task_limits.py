"""Kurumun görev ayarları (OT O4 §10, ADR-076 eki; TL K1–K2): kurum sahibi kademe 3–4 eşiklerini ve korumaları
portaldan değiştirir — platform aralığı (`BOUNDS`) içinde, iki kat kuralı olmadan; kapasite, onay süresi ve platform
kararları operatörde kalır (görünür, değiştirilemez). Aynı kısıt satırı: son yazan geçerli, geçmişte kimin koyduğu
(`kurum:` öneki). Gerekçe isteğe bağlı; değişiklik her zaman denetimde (eski → yeni, kim, ne zaman)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from hisar_core.permissions import Perm
from modules.harness.domain.task_limits import PLATFORM, TENANT_ACTOR, TENANT_GROUPS, group_of
from modules.harness.domain.tasks import AUTONOMOUS
from modules.harness.ports import TaskScope

HISTORY = 500
DEFAULT_REASON = "kurum ayarı"


@dataclass(frozen=True)
class TaskLimitRow:
    key: str
    group: str                 # level3 | level4 | guard | email | platform (kişi bütçesi, web araması: kendi grupları)
    value: int
    default: int
    min: int | None
    max: int | None
    editable: bool
    set_by: str | None         # tenant | operator | None (varsayılan)


class TaskLimitsService:
    """`groups` / `platform`: hangi kısıtlar kurum sahibinin, hangileri yalnızca görünür (varsayılan görev ayarları;
    kişi bütçesi aynı mekanizmayla `USAGE_GROUPS`)."""

    def __init__(self, scope: TaskScope, groups: dict[str, tuple[Limit, ...]] = TENANT_GROUPS,
                 platform: tuple[Limit, ...] = PLATFORM, *, count_autonomous: bool = True) -> None:
        self._scope, self._groups, self._platform = scope, groups, platform
        self._editable_keys = frozenset(k for keys in groups.values() for k in keys)
        self._count_autonomous = count_autonomous

    async def view(self, actor: Principal) -> tuple[list[TaskLimitRow], int]:
        """(satırlar, kademe 3–4'teki görev sayısı — eşik sıkılaşınca tetikte inebilecekler). Herkes okur, yalnızca
        owner değiştirir."""
        async with self._scope(actor.tenant_id) as uow:
            effective = await uow.limits.effective(actor.tenant_id)
            overrides = await uow.limits.overrides(actor.tenant_id)
            history = await uow.limit_history.recent(HISTORY)
            autonomous = sum(1 for t in await uow.tasks.all() if t.level >= AUTONOMOUS) \
                if self._count_autonomous else 0
            last_by: dict[str, str] = {}
            for h in history:                        # en yeni önce: anahtarın son değişikliği
                last_by.setdefault(h["key"], _by(h))
            rows = [TaskLimitRow(k.value, group_of(k, self._groups), effective[k], uow.limits.default(k),
                                 BOUNDS[k][0] if k in BOUNDS else None, BOUNDS[k][1] if k in BOUNDS else None,
                                 actor.can(Perm.TASK_LIMITS) and k in self._editable_keys,
                                 None if k not in overrides else
                                 "tenant" if last_by.get(k.value, "").startswith(TENANT_ACTOR) else "operator")
                    for k in [*(k for keys in self._groups.values() for k in keys), *self._platform]]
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
            if last is not None and not _by(last).startswith(TENANT_ACTOR):
                raise AppError("forbidden", 403, "Bu değeri operatör koydu; varsayılana operatör döndürür")
            await uow.limits.reset(actor.tenant_id, limit, TENANT_ACTOR + actor.subject,
                                   (reason or "").strip()[:300] or DEFAULT_REASON, by_tenant=True)

    def _editable(self, actor: Principal, key: str) -> Limit:
        actor.require(Perm.TASK_LIMITS)
        try:
            limit = Limit(key)
        except ValueError:
            raise AppError("not_found", 404, "Bilinmeyen ayar") from None
        if limit not in self._editable_keys:
            raise AppError("forbidden", 403, "Bu ayarı operatör değiştirir")
        return limit


def _by(change: dict[str, Any]) -> str:
    """Kısıt değişikliğini yapan (`detail.by`); yoksa boş."""
    detail: dict[str, Any] = change.get("detail") or {}
    return str(detail.get("by") or "")

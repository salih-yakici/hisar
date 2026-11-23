"""Kurum kısıtları konsoldan (ADR-032 › 3b): `make limit-set`in web karşılığı, aynı kurallar (LimitsService)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.text import clean_text
from modules.platform.domain.limits_admin import (
    GROUPS,
    HISTORY,
    TEAM_LIMITS,
    LimitChange,
    LimitRow,
    check_model_ceiling,
    editable,
    max_allowed,
)
from modules.platform.ports import OpsDirectory, PlatformScope
from modules.platform.services.provisioning import ProvisioningService


def _limit_change(row: dict[str, Any]) -> LimitChange:
    """Kısıt geçmişi satırı (denetim kaydı: anahtar, ayrıntı, zaman)."""
    detail: dict[str, Any] = row["detail"] or {}
    return LimitChange(row["key"], detail.get("old"), detail.get("new"), str(detail.get("by") or ""),
                       str(detail.get("reason") or ""), bool(detail.get("reset")), row["created_at"])


class OpsLimitsService:
    def __init__(self, directory: OpsDirectory, scope: PlatformScope, defaults: Mapping[Limit, int],
                 provisioning: ProvisioningService, model_context: int, hints: dict[Limit, str] | None = None) -> None:
        """`model_context`: kurum sohbet modellerinin en büyük bağlamı (models.toml) — token kısıtlarının tavanı.
        `hints`: kısıt → ne işe yarar (limits.toml yorumu)."""
        self._directory, self._scope, self._defaults = directory, scope, defaults
        self._provisioning, self._context, self._hints = provisioning, model_context, hints or {}

    @property
    def model_context(self) -> int:
        return self._context

    async def view(self, slug: str) -> tuple[list[LimitRow], list[LimitChange]]:
        tenant_id = await self._tenant(slug)
        async with self._scope(tenant_id) as uow:
            effective = await uow.limits.effective(tenant_id)
            overrides = await uow.limits.overrides(tenant_id)
            history = await uow.limit_history.recent(HISTORY)
        rows = [LimitRow(limit.value, group, self._defaults[limit], overrides.get(limit), effective[limit],
                         max_allowed(limit, effective[limit], self._context), self._hints.get(limit, ""))
                for group, keys in GROUPS.items() for limit in keys]
        return rows, [_limit_change(h) for h in history]

    async def change(self, slug: str, key: str, value: int, reason: str, actor: str) -> None:
        limit = editable(key)
        check_model_ceiling(limit, value, self._context)
        tenant_id = await self._tenant(slug)
        async with self._scope(tenant_id) as uow:
            await uow.limits.change(tenant_id, limit, value, actor, _reason(reason))
        if limit in TEAM_LIMITS:
            await self._provisioning.sync_team_limits(tenant_id)

    async def reset(self, slug: str, key: str, reason: str, actor: str) -> None:
        limit = editable(key)
        tenant_id = await self._tenant(slug)
        async with self._scope(tenant_id) as uow:
            await uow.limits.reset(tenant_id, limit, actor, _reason(reason))
        if limit in TEAM_LIMITS:
            await self._provisioning.sync_team_limits(tenant_id)

    async def _tenant(self, slug: str) -> UUID:
        entry = next((r for r in await self._directory.list() if r["slug"] == slug), None)
        if entry is None:
            raise AppError("tenant_not_found", 404, "Kurum bulunamadı")
        return entry["tenant_id"]


OPS_NOTE_MIN, OPS_NOTE_MAX = 3, 300      # operatör gerekçesi ve notu (kısıt, SSO)


def _reason(reason: str) -> str:
    return clean_text(reason, OPS_NOTE_MAX, "Gerekçe", min_len=OPS_NOTE_MIN)

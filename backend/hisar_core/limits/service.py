from collections.abc import Mapping
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits.catalog import BOUNDS, FLAGS, Limit, Scope, scope_of
from hisar_core.limits.ports import LimitStore

MAX_INCREASE_FACTOR = 2  # docs/11: tek seferde iki katından fazla artırılmaz


class LimitsService:
    """Etkin değer = kiracı değeri ?? platform varsayılanı (docs/11-kisitlar.md)."""

    def __init__(self, defaults: Mapping[Limit, int], store: LimitStore) -> None:
        self._defaults, self._store = defaults, store

    def default(self, limit: Limit) -> int:
        """Platform varsayılanı (limits.toml)."""
        return self._defaults[limit]

    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        if scope_of(limit) is Scope.GLOBAL:
            return self._defaults[limit]
        return (await self._store.overrides(tenant_id)).get(limit, self._defaults[limit])

    async def overrides(self, tenant_id: UUID) -> dict[Limit, int]:
        """Kiracıya özel değerler (yalnızca TENANT kapsamı anlamlıdır)."""
        return {k: v for k, v in (await self._store.overrides(tenant_id)).items() if scope_of(k) is Scope.TENANT}

    async def effective(self, tenant_id: UUID) -> dict[Limit, int]:
        overrides = await self._store.overrides(tenant_id)
        return {
            limit: overrides.get(limit, default) if scope_of(limit) is Scope.TENANT else default
            for limit, default in self._defaults.items()
        }

    async def change(self, tenant_id: UUID, limit: Limit, value: int, actor: str, reason: str,
                     within_bounds: bool = False) -> int:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
        """Kiracı değerini değiştirir; eski değeri döner. Gevşetme süreci kuralları burada. `within_bounds`: kurumun
        kendi değişikliği (OT O4 §10) — yalnızca platform aralığı (`BOUNDS`) geçerli, iki kat kuralı yok."""
        if scope_of(limit) is Scope.GLOBAL:
            raise AppError("limit_not_tenant_scoped", 400, f"{limit} yalnızca platform varsayılanıdır")
        if value < 0:
            raise AppError("limit_invalid_value", 400, "Değer negatif olamaz")
        if limit in FLAGS and value not in (0, 1):
            raise AppError("limit_invalid_value", 400, f"{limit} bayraktır: 0 ya da 1")
        if limit in BOUNDS and not BOUNDS[limit][0] <= value <= BOUNDS[limit][1]:
            low, high = BOUNDS[limit]
            raise AppError("limit_invalid_value", 400, f"{limit}: {low}–{high} arası olmalı (platform sınırı)")
        if not reason.strip():
            raise AppError("limit_reason_required", 400, "Gerekçe (metrik kanıtı) zorunlu")

        current = await self.get(tenant_id, limit)
        if within_bounds and limit not in BOUNDS:
            raise AppError("limit_not_tenant_scoped", 400, f"{limit}: kurumca değiştirilemez (platform aralığı yok)")
        if not within_bounds and limit not in FLAGS and value > current * MAX_INCREASE_FACTOR:
            raise AppError(
                "limit_increase_too_large", 400,
                f"{limit}: {current} → {value} iki katını aşıyor; en fazla {current * MAX_INCREASE_FACTOR}",
            )
        await self._store.save(tenant_id, limit, current, value, actor, reason.strip())
        return current

    async def reset(self, tenant_id: UUID, limit: Limit, actor: str, reason: str) -> tuple[int, int]:
        """Kiracı değerini kaldırır → platform varsayılanını izler (toml değişirse o da değişir).
        2× kuralı uygulanmaz: varsayılan zaten PR ile onaylanmış değerdir. (eski, yeni) döner."""
        if not reason.strip():
            raise AppError("limit_reason_required", 400, "Gerekçe zorunlu")
        overrides = await self._store.overrides(tenant_id)
        if limit not in overrides:
            raise AppError("limit_not_overridden", 400, f"{limit} için kiracıya özel değer yok")
        old, new = overrides[limit], self._defaults[limit]
        await self._store.remove(tenant_id, limit, old, new, actor, reason.strip())
        return old, new

"""platform sözleşme sahtesi: `FakeTenants` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID

from hisar_core.errors import AppError
from modules.platform.contract import (
    Tenant,
    TenantStatus,
)

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeTenants:
    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def get(self) -> Tenant | None:
        return self._w.tenants.get(self._t)

    async def create(self, name: str, slug: str, requested_by: str, requester_email: str | None = None) -> Tenant:
        if any(t.slug == slug for t in self._w.tenants.values()):
            raise AppError("slug_taken", 409, "x")
        if any(sub == requested_by and self._w.tenants[tid].status in
               (TenantStatus.PENDING_APPROVAL, TenantStatus.PROVISIONING)
               for tid, sub in self._w.requested_by.items()):
            raise AppError("signup_pending", 409, "x")     # kısmi benzersiz indeksin karşılığı
        t = Tenant(self._t, name, slug, TenantStatus.PENDING_APPROVAL)
        self._w.tenants[self._t] = t
        self._w.users.setdefault(self._t, {})
        self._w.requested_by[self._t] = requested_by
        return t

    async def transition(self, allowed_from, to) -> bool:
        t = self._w.tenants.get(self._t)
        if t is None or t.status not in allowed_from:
            return False
        self._w.tenants[self._t] = replace(t, status=to)
        return True

    async def release_slug(self) -> None:
        t = self._w.tenants[self._t]
        self._w.tenants[self._t] = replace(t, slug=f"{t.slug}~reddedildi~{str(t.id)[:8]}")

    async def set_litellm_team(self, team_id: str) -> None:
        self._w.team_ids[self._t] = team_id

    async def litellm_team(self) -> str | None:
        return self._w.team_ids.get(self._t)

    # kurumun saat dilimi (DZ3 A5): boşsa kurulum varsayılanı
    async def timezone(self) -> str:
        from hisar_core.config import get_settings
        return self._w.__dict__.get("timezones", {}).get(self._t) or get_settings().default_timezone

    async def set_timezone(self, name: str | None) -> None:
        self._w.__dict__.setdefault("timezones", {})[self._t] = name

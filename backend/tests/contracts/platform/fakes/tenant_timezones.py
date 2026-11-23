"""platform sözleşme sahtesi: `FakeTenantTimezones` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID


class FakeTenantTimezones:
    """`TenantTimezones` (DZ3 A5): kurumun dilimi; ayarlanmamış kurumda kurulum varsayılanı."""

    def __init__(self, zones: Mapping[UUID, str] | None = None) -> None:
        self.zones = dict(zones or {})

    async def timezone(self, tenant_id: UUID) -> str:
        from hisar_core.config import get_settings
        return self.zones.get(tenant_id) or get_settings().default_timezone

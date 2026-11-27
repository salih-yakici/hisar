"""platform sözleşme sahtesi: `FakeTenantGuardrailSettings` (paket: `tests/contracts/platform/fakes/__init__.py`)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from modules.platform.contract import GuardrailSettings


class FakeTenantGuardrailSettings:
    """`TenantGuardrailSettings` (GS 1b): kurumun kayıtlı ayarı; ayarlanmamış kurumda None."""

    def __init__(self, settings: Mapping[UUID, GuardrailSettings] | None = None) -> None:
        self.saved = dict(settings or {})

    async def settings(self, tenant_id: UUID) -> GuardrailSettings | None:
        return self.saved.get(tenant_id)

"""Operatör kokpiti: kurumların canlı kapasitesi (ADR-087) — kapıda çalışan ve sırada bekleyen kök koşu, kurumun
eşzamanlı sınırına karşı. Yalnızca sayılar."""
from __future__ import annotations

from dataclasses import dataclass

from hisar_core.limits import Limit
from modules.harness.contract import GateProbe
from modules.platform.contract import TenantStatus
from modules.platform.ports import OpsDirectory, PlatformScope


@dataclass(frozen=True)
class TenantCapacity:
    slug: str
    name: str
    active: int
    waiting: int
    limit: int


class OpsCapacityService:
    def __init__(self, directory: OpsDirectory, scope: PlatformScope, probe: GateProbe | None) -> None:
        self._directory, self._scope, self._probe = directory, scope, probe

    async def tenants(self) -> list[TenantCapacity]:
        """Etkin kurumlar; kapı yoklanamıyorsa (Redis yok) boş liste: kokpit kapasiteyi göstermez."""
        if self._probe is None:
            return []
        tenants = await self._directory.list(TenantStatus.ACTIVE)
        loads = await self._probe.load([t["tenant_id"] for t in tenants])
        rows: list[TenantCapacity] = []
        for t in tenants:
            async with self._scope(t["tenant_id"]) as uow:
                limit = (await uow.limits.effective(t["tenant_id"]))[Limit.AGENT_CONCURRENCY]
            load = loads.get(t["tenant_id"])
            rows.append(TenantCapacity(t["slug"], t.get("name") or t["slug"], load.active if load else 0,
                                       load.waiting if load else 0, limit))
        return sorted(rows, key=lambda r: (-(r.active + r.waiting) / max(r.limit, 1), r.slug))

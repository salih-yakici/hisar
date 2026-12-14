"""Kurumun saati (DZ3 A5, ANAYASA §7.15): ajan çalıştırmasının bugünü, saat aracı ve kişinin aylık bütçe dönemi
kurumun saat dilimiyle. Dilim platform sözleşmesinden (`TenantTimezones`), değerlendirme anında okunur."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from hisar_core.config import get_settings
from modules.harness.domain.prompt import local_clock
from modules.platform.contract import TenantTimezones


class TenantClockSource:
    """`TenantClock`: kurum → (saat dilimi, o dilimdeki saat). `zones` verilmezse kurulum varsayılanı (yalnızca
    test kurulumları; uygulama bileşimi her zaman verir)."""

    def __init__(self, now: Callable[[], datetime], zones: TenantTimezones | None) -> None:
        self._now, self._zones = now, zones

    async def __call__(self, tenant_id: UUID) -> tuple[str, Callable[[], datetime]]:
        timezone = await self._zones.timezone(tenant_id) if self._zones is not None \
            else get_settings().default_timezone
        return timezone, local_clock(self._now, timezone)

    async def local(self, tenant_id: UUID) -> datetime:
        """Şu an, kurumun saat diliminde."""
        _, now = await self(tenant_id)
        return now()

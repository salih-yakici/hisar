"""Toplu maske (KAY, ADR-112): koşu ayrıntısının metinleri saklanmadan önce kesilir ve gizlenir. Metin saklanmaz,
loglanmaz, sayılmaz.

Aynı süreç bütün kurumların koruma denetimini yaptığı için iş sınırlıdır (K5, Ş4): süreçte aynı anda tek istek; her
metinden sonra `YIELD_S` beklenir ki bekleyen denetimler ilerlesin; istek sıra beklemesi dahil `BATCH_TIMEOUT_S`'de
biter; istemci vazgeçtiyse sıradaki metne geçilmez. Bitmeyen istek hiçbir metin döndürmez (fail-closed)."""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from uuid import UUID

from hisar_core.errors import AppError
from modules.guard.contract import Excerpt, TenantExcerpts

BATCH_TIMEOUT_S = 5.0
YIELD_S = 0.02


class ExcerptService:
    def __init__(self, tenants: TenantExcerpts) -> None:
        self._tenants = tenants
        self._one = asyncio.Lock()

    async def mask(self, tenant_id: UUID, texts: Sequence[str], limit: int,
                   abandoned: Callable[[], bool]) -> list[Excerpt]:
        out: list[Excerpt] = []
        try:
            async with asyncio.timeout(BATCH_TIMEOUT_S), self._one:
                excerpt = await self._tenants.excerpter(tenant_id)
                for text in texts:
                    if abandoned():
                        raise AppError("internal_error", 500, "Maskeleme bırakıldı: istemci bağlantıyı kapattı")
                    out.append(excerpt(text, limit))
                    await asyncio.sleep(YIELD_S)
        except TimeoutError as exc:
            raise AppError("internal_error", 500, "Maskeleme süresinde bitmedi") from exc
        return out

"""Kurum kapısında sıra (ADR-087): kapı doluysa reddetmek yerine ilk gelen ilk girer. Bekleyen sıradaki yeri
değiştikçe öğrenir (akışta "sırada" olayı); süre dolarsa `agent_busy`. Vazgeçen (istemci koptu, iptal) sıradan
çıkar; çıkış ayrı görevde, iptal edilmiş kapsamda da tamamlanır (GateLease ile aynı neden, ADR-050)."""
from __future__ import annotations

import asyncio
import secrets
import time
from collections.abc import AsyncIterator
from uuid import UUID

from hisar_core import metrics
from hisar_core.errors import AppError
from modules.harness.ports import Gate

POLL_S = 1.0                         # bekleyenin yoklama aralığı (aynı zamanda yaşam sinyali, BEAT_S'den kısa)
_CANCELS: set[asyncio.Task] = set()


def busy() -> AppError:
    return AppError("agent_busy", 429, "Kurumda aynı anda çalışan asistan sınırı dolu ve sıra gelmedi; "
                    "biraz sonra tekrar dene")


async def turns(gate: Gate, tenant: UUID, limit: int, wait_s: float, *,
                background: bool = False) -> AsyncIterator[int]:
    """Sıradaki yer değiştikçe yer (n > 0), girince 0 ve biter. Süre dolarsa `agent_busy` (AppError)."""
    ticket, started, last, entered = secrets.token_hex(8), time.monotonic(), None, False
    try:
        while True:
            position = await gate.join(tenant, limit, ticket)
            waited = time.monotonic() - started
            if position == 0:
                entered = True
                metrics.observe_agent_queue("waited" if last is not None else "direct", background, waited)
                yield 0
                return
            if position != last:
                last = position
                yield position
            if waited >= wait_s:
                metrics.observe_agent_queue("timeout", background, waited)
                raise busy()
            await asyncio.sleep(POLL_S)
    finally:
        if not entered:
            task = asyncio.get_running_loop().create_task(gate.cancel(tenant, ticket))
            _CANCELS.add(task)
            task.add_done_callback(_CANCELS.discard)


async def enter(gate: Gate, tenant: UUID, limit: int, wait_s: float, *, background: bool = False) -> None:
    """Akışsız çağıran (API, arka plan koşusu): sırada sessizce bekler; süre dolarsa `agent_busy`."""
    async for _ in turns(gate, tenant, limit, wait_s, background=background):
        pass

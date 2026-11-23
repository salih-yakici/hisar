"""Kurum kapısında sıra (ADR-087): kapı doluysa reddetmek yerine ilk gelen ilk girer. Bekleyen sıradaki yeri
değiştikçe öğrenir (akışta "sırada" olayı); süre dolarsa `agent_busy`. Vazgeçen (istemci koptu, iptal) sıradan
çıkar; çıkış ayrı görevde, iptal edilmiş kapsamda da tamamlanır (ADR-050). Giren kişinin kira kimliği bileti
(DZ3 A2): kirayı `gate_lease.GateLease` tutar."""
from __future__ import annotations

import asyncio
import secrets
import time
from collections.abc import AsyncGenerator
from uuid import UUID

from hisar_core import metrics
from hisar_core.errors import AppError
from modules.harness.ports import Gate

POLL_S = 1.0                         # bekleyenin yoklama aralığı (aynı zamanda yaşam sinyali, BEAT_S'den kısa)
_CANCELS: set[asyncio.Task[None]] = set()


def busy() -> AppError:
    return AppError("agent_busy", 429, "Kurumda aynı anda çalışan asistan sınırı dolu ve sıra gelmedi; "
                    "biraz sonra tekrar dene")


def new_ticket() -> str:
    return secrets.token_hex(8)


async def turns(gate: Gate, tenant: UUID, limit: int, wait_s: float, ticket: str, *,
                background: bool = False) -> AsyncGenerator[int]:
    """Sıradaki yer değiştikçe yer (n > 0), girince 0 ve biter (kira kimliği `ticket`). Süre dolarsa `agent_busy`."""
    started, last, entered = time.monotonic(), None, False
    try:
        while True:
            position = await gate.join(tenant, limit, ticket)
            waited = time.monotonic() - started
            if position == 0:
                entered = True
                metrics.observe_agent_queue("waited" if last is not None else "direct", background=background,
                                            seconds=waited)
                yield 0
                return
            if position != last:
                last = position
                yield position
            if waited >= wait_s:
                metrics.observe_agent_queue("timeout", background=background, seconds=waited)
                raise busy()
            await asyncio.sleep(POLL_S)
    finally:
        if not entered:
            task = asyncio.get_running_loop().create_task(gate.cancel(tenant, ticket))
            _CANCELS.add(task)
            task.add_done_callback(_CANCELS.discard)


async def enter(gate: Gate, tenant: UUID, limit: int, wait_s: float, *, background: bool = False) -> str:
    """Akışsız çağıran (API, arka plan koşusu): sırada sessizce bekler, kira kimliğini döner; süre dolarsa
    `agent_busy`."""
    ticket = new_ticket()
    async for _ in turns(gate, tenant, limit, wait_s, ticket, background=background):
        pass
    return ticket

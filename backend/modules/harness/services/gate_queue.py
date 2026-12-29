"""Kurum kapısında sıra (ADR-087): kapı doluysa reddetmek yerine ilk gelen ilk girer. Bekleyen sıradaki yeri
değiştikçe öğrenir (akışta "sırada" olayı); süre dolarsa `agent_busy`. Vazgeçen (istemci koptu, iptal) sıradan
çıkar; çıkış ayrı görevde, iptal edilmiş kapsamda da tamamlanır (ADR-050). Giren kişinin kira kimliği bileti
(DZ3 A2): kirayı `gate_lease.GateLease` tutar."""
from __future__ import annotations

import asyncio
import secrets
import time
from collections.abc import AsyncGenerator
from contextlib import aclosing
from uuid import UUID

from hisar_core import metrics
from hisar_core.errors import AppError
from modules.harness.domain.gate import HEARTBEAT_S
from modules.harness.ports import Gate

POLL_S = 1.0                         # bekleyenin yoklama aralığı (aynı zamanda yaşam sinyali, BEAT_S'den kısa)
_CANCELS: set[asyncio.Task[None]] = set()       # süren vazgeçmeler: görev toplanmasın


def busy() -> AppError:
    return AppError("agent_busy", 429, "Kurumda aynı anda çalışan asistan sınırı dolu ve sıra gelmedi; "
                    "biraz sonra tekrar dene")


def new_ticket() -> str:
    return secrets.token_hex(8)


async def places(gate: Gate, key: UUID, limit: int, wait_s: float, ticket: str) -> AsyncGenerator[int]:
    """Sıradaki yer (n > 0) değiştikçe, değişmese de en geç `HEARTBEAT_S`'de bir (akış sessiz kalmasın, CAK); girince
    0 ve biter (kira kimliği `ticket`). Süre dolarsa 0 vermeden biter. Girmeden çıkan sıradan düşer."""
    started, last, told, entered = time.monotonic(), None, 0.0, False
    try:
        while True:
            position = await gate.join(key, limit, ticket)
            now = time.monotonic()
            if position == 0:
                entered = True
                yield 0
                return
            if position != last or now - told >= HEARTBEAT_S:
                last, told = position, now
                yield position
            left = wait_s - (now - started)
            if left <= 0:
                return
            await asyncio.sleep(min(POLL_S, left))
    finally:
        if not entered:
            task = asyncio.get_running_loop().create_task(_give_up(gate, key, ticket))
            _CANCELS.add(task)
            task.add_done_callback(_CANCELS.discard)


async def _give_up(gate: Gate, key: UUID, ticket: str) -> None:
    """Sıradan çıkar; iptal tam girişe denk geldiyse (yanıt okunamadı) alınmış yeri de bırakır."""
    await gate.cancel(key, ticket)
    await gate.leave(key, ticket)


async def turns(gate: Gate, tenant: UUID, limit: int, wait_s: float, ticket: str, *,
                background: bool = False) -> AsyncGenerator[int]:
    """Asistan kapısının sırası (`places`, ölçümüyle). Süre dolarsa `agent_busy`."""
    started, waited = time.monotonic(), False
    async with aclosing(places(gate, tenant, limit, wait_s, ticket)) as spots:
        async for position in spots:
            if position == 0:
                metrics.observe_agent_queue("waited" if waited else "direct", background=background,
                                            seconds=time.monotonic() - started)
                yield 0
                return
            waited = True
            yield position
    metrics.observe_agent_queue("timeout", background=background, seconds=time.monotonic() - started)
    raise busy()


async def enter(gate: Gate, tenant: UUID, limit: int, wait_s: float, *, background: bool = False) -> str:
    """Akışsız çağıran (API, arka plan koşusu): sırada sessizce bekler, kira kimliğini döner; süre dolarsa
    `agent_busy`."""
    ticket = new_ticket()
    async for _ in turns(gate, tenant, limit, wait_s, ticket, background=background):
        pass
    return ticket

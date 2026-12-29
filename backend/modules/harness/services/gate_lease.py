"""Kurum kapısındaki kira (ADR-050; DZ3 A2, ANAYASA §5 kira + yaşam sinyali): tazeleme ve iptale dayanıklı bırakma.

Koşu sürdükçe kira `HEARTBEAT_S` aralıkla tazelenir, en çok koşunun izinli süresi kadar (`run_limit_s`, kısıtlardan):
takılı koşu kapıyı süresiz tutmaz. Bırakma iptale dayanıklıdır: istemci koptuğunda Starlette isteği anyio ile iptal
eder ve iptal edilmiş kapsamda `finally` içindeki her `await` yeniden iptal edilir — korumasız `leave` tamamlanmıyor,
yer sızıyordu (2026-10-12 e2e). `Gate.leave` bu yüzden `anyio.CancelScope(shield=True)` içinde tamamlanır (Redis
adaptörü; süreç içi kapıda bekleme yok). Bırakma yine de çalışmazsa (süreç çöktü, Redis'e ulaşılamadı) tazelenmeyen
kira `LEASE_S` sonra kendiliğinden düşer.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import aclosing
from uuid import UUID

from hisar_core.limits import Limit
from modules.harness.domain.gate import HEARTBEAT_S, code_call_s, max_run_s
from modules.harness.ports import Gate, TenantLimits
from modules.harness.services.gate_queue import new_ticket, places

log = logging.getLogger("hisar.agent")


async def run_limit_s(limits: TenantLimits, tenant_id: UUID) -> int:
    """Kurumun kısıtlarından en uzun koşu (sn): kira tazelemesinin ve thread'e bağlanan bekleyişin tavanı."""
    return max_run_s(await limits.get(tenant_id, Limit.AGENT_MAX_TURNS),
                     await limits.get(tenant_id, Limit.TOOL_CALL_TIMEOUT_S),
                     await limits.get(tenant_id, Limit.DELEGATE_TIMEOUT_S),
                     await limits.get(tenant_id, Limit.PLAN_TIMEOUT_S),
                     code_call_s(await limits.get(tenant_id, Limit.SANDBOX_QUEUE_WAIT_S),
                                 await limits.get(tenant_id, Limit.SANDBOX_EXEC_TIMEOUT_S)))


class GateLease:
    """Kapıdaki tek giriş: `start` yaşam sinyalini başlatır, `release` bir kez bırakır (ikinci çağrı etkisiz)."""

    def __init__(self, gate: Gate, tenant_id: UUID, lease: str, max_run_s: float) -> None:
        self._gate, self._tenant, self._lease, self._max_run_s = gate, tenant_id, lease, max_run_s
        self._beat: asyncio.Task[None] | None = None
        self._released = False

    def start(self) -> None:
        if self._beat is None and not self._released:
            self._beat = asyncio.get_running_loop().create_task(self._heartbeat())

    async def release(self) -> None:
        if self._released:
            return
        self._released = True
        if self._beat is not None:
            self._beat.cancel()
        try:
            await self._gate.leave(self._tenant, self._lease)
        except Exception:
            log.warning("agent.gate_leave_failed", exc_info=True)        # kira LEASE_S sonra kendiliğinden düşer

    async def _heartbeat(self) -> None:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._max_run_s
        while True:
            await asyncio.sleep(HEARTBEAT_S)
            if loop.time() >= deadline:
                log.warning("agent.gate_lease_max_run")                 # tazeleme durur, kira LEASE_S sonra düşer
                return
            try:
                alive = await self._gate.renew(self._tenant, self._lease)
            except Exception:
                log.warning("agent.gate_renew_failed", exc_info=True)
                continue
            if not alive:
                log.warning("agent.gate_lease_lost")
                return


async def acquire(gate: Gate, key: UUID, limit: int, wait_s: float, hold_s: float,
                  on_wait: Callable[[int], None] = lambda position: None) -> GateLease | None:
    """Sıraya girer, sıra gelince yaşam sinyali işleyen kirayı döner; `wait_s` dolarsa None. `on_wait`: sıradaki yer."""
    ticket = new_ticket()
    async with aclosing(places(gate, key, limit, wait_s, ticket)) as spots:
        async for position in spots:
            if position:
                on_wait(position)
                continue
            lease = GateLease(gate, key, ticket, hold_s)
            lease.start()
            return lease
    return None

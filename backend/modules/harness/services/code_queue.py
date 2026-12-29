"""Kod çalıştırma sırası (CAK; ADR-087 kapısı ayrı anahtarlarla): aynı anda alan açan ya da komut çalıştıran çağrılar
sınırlıdır. Yer önce kurumun, sonra platformun kapısından alınır, ters sırada bırakılır; model düşünürken tutulmaz.
Adil paylaşımdır, güvenlik sınırı değil (o sınır pod kaynakları, açık alan sayısı ve kota).

Bir çağrının bütün beklemeleri (iki kapı ve açık alan sınırı) tek süreden düşer (`Wait`); dolunca `sandbox_busy`.
Kapıya ulaşılamazsa sırasız çalıştırılmaz. Akıştaki sıra olayı koşunundur (`QueueNotice`): konum yalnızca kurumun kendi
sırasından, platform ya da açık alan beklenirken sabit 1 (başka kurumların yükü görünmez).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from langgraph.config import get_stream_writer

from hisar_core.errors import AppError
from modules.harness.domain.gate import HEARTBEAT_S
from modules.harness.ports import Gate
from modules.harness.services.gate_lease import GateLease, acquire

log = logging.getLogger("hisar.agent")
PLATFORM = UUID(int=0)               # platform kapısının tek anahtarı (kapının ad alanı ayrı, kurumla çakışmaz)
RETRY_S = 2.0                        # açık alan sınırı doluyken yeniden denemeden önce beklenen


@dataclass(frozen=True)
class CodeGates:
    """Kod çalıştırmanın kapıları: kurumun payı, platformun toplamı, konuşma başına kaydetme kilidi. Her biri kendi
    anahtar ad alanında, asistan kapısından ayrı."""
    tenant: Gate
    platform: Gate
    workspace: Gate


@dataclass(frozen=True)
class Shares:
    per_tenant: int
    total: int
    wait_s: float                    # bir çağrının bütün beklemelerinin toplamı
    hold_s: float                    # bir yerin en uzun tutuluşu (açılış + komut): kira bundan sonra tazelenmez


def shares(per_tenant: int, total: int, wait_s: float, hold_s: float) -> Shares:
    """Kurum değeri yükseltilse de platformun bütün yerlerini tek kurum tutamaz."""
    total = max(1, total)
    return Shares(max(1, min(per_tenant, total - 1)), total, wait_s, hold_s)


def unavailable() -> AppError:
    return AppError("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı")


class Wait:
    """Bir kod çağrısının bekleme hakkı: yalnızca beklerken azalır."""

    def __init__(self, total_s: float) -> None:
        self._total, self._used = total_s, 0.0
        self._since: float | None = None

    @property
    def used(self) -> float:
        return self._used + (time.monotonic() - self._since if self._since is not None else 0.0)

    @property
    def left(self) -> float:
        return max(0.0, self._total - self.used)

    def charge(self, seconds: float) -> None:
        self._used += seconds

    def __enter__(self) -> None:
        self._since = time.monotonic()

    def __exit__(self, *exc: object) -> None:
        self._used, self._since = self.used, None


@dataclass
class QueueNotice:
    """Koşunun sıra olayı: bekleyen çağrıların en öndekinin yeri, beklerken en geç `HEARTBEAT_S`'de bir yinelenir;
    bekleyen kalmayınca 0 (sıra geldi). Bekleme süresi dolan ya da vazgeçen çağrı 0 yayımlamaz. Zincirde tektir:
    alt asistan ve alt görev kökünkünü kullanır."""
    emit: Callable[[dict[str, Any]], None] | None = None
    _waiting: dict[Wait, int] = field(default_factory=dict[Wait, int])
    _last: int = 0
    _told: float = 0.0

    def bind(self) -> None:
        """Kökün akış yazıcısı ilk araç çağrısında bağlanır: iç içe grafiğin kendi yazıcısı ana akışa ulaşmaz."""
        if self.emit is None:
            self.emit = get_stream_writer()

    def waiting(self, call: Wait, position: int) -> None:
        self._waiting[call] = position
        self._tell()

    def turned(self, call: Wait) -> None:
        if self._waiting.pop(call, None) is None:
            return                                   # hiç beklemedi: olay yok
        if not self._waiting:                        # başka bekleyen varsa yeni yerini kendi yoklamasında söyler
            self._send(0)

    def gone(self, call: Wait) -> None:
        self._waiting.pop(call, None)

    def _tell(self) -> None:
        position = min(self._waiting.values())
        if position != self._last or time.monotonic() - self._told >= HEARTBEAT_S:
            self._send(position)

    def _send(self, position: int) -> None:
        self._last, self._told = position, time.monotonic()
        if self.emit is not None:
            self.emit({"type": "queued", "position": position, "reason": "code"})


class Slot:
    """Tutulan çalışma yeri (kurum + platform kirası); bir kez, ters sırada bırakılır."""

    def __init__(self, queue: CodeQueue, tenant: GateLease, platform: GateLease) -> None:
        self._queue, self._tenant, self._platform = queue, tenant, platform
        self._since = time.monotonic()
        self.held = True

    async def release(self) -> None:
        if not self.held:
            return
        self.held = False
        self._queue.busy_s += time.monotonic() - self._since
        try:
            await self._platform.release()
        finally:
            await self._tenant.release()


class CodeQueue:
    """Bir koşunun kod sırası; kökün ve alt görevlerinin çağrıları ortak kullanır."""

    def __init__(self, gates: CodeGates, tenant_id: UUID, limits: Shares, notice: QueueNotice) -> None:
        self._gates, self._tenant, self._limits, self._notice = gates, tenant_id, limits, notice
        self.busy_s = 0.0                            # çalışma yeri tutulan toplam süre (günlük)

    @property
    def wait_s(self) -> float:
        return self._limits.wait_s

    def wait(self) -> Wait:
        return Wait(self._limits.wait_s)

    async def enter(self, wait: Wait, *, announce: bool = True) -> Slot:
        """İki kapıdan yer alır. `announce=False`: açık alan beklenirken yeniden deneme; "sıra geldi" alan açılınca
        söylenir (`arrived`)."""
        before = wait.used
        scopes: list[str] = []
        try:
            tenant = await self._take(self._gates.tenant, self._tenant, self._limits.per_tenant, wait, "tenant", scopes)
            try:
                platform = await self._take(self._gates.platform, PLATFORM, self._limits.total, wait, "platform",
                                            scopes)
            except BaseException:
                await tenant.release()
                raise
        except AppError as exc:
            self._log(wait.used - before, "timeout" if exc.code == "sandbox_busy" else "failed", scopes)
            raise
        self._log(wait.used - before, "waited" if scopes else "direct", scopes)
        if announce:
            self._notice.turned(wait)
        return Slot(self, tenant, platform)

    async def pause(self, wait: Wait) -> None:
        """Açık alan sınırı dolu: yer bırakılmışken kısa bekleyiş. Süre dolduysa `sandbox_busy`."""
        if wait.left <= 0:
            self._log(wait.used, "timeout", ["open"])
            raise _busy()
        self._notice.waiting(wait, 1)
        with wait:
            await asyncio.sleep(min(RETRY_S, wait.left))

    def arrived(self, wait: Wait) -> None:
        self._notice.turned(wait)

    def leave(self, wait: Wait) -> None:
        """Çağrı bitti ya da vazgeçti: sıra olayında artık sayılmaz."""
        self._notice.gone(wait)

    async def _take(self, gate: Gate, key: UUID, limit: int, wait: Wait, scope: str, scopes: list[str]) -> GateLease:
        def told(position: int) -> None:
            if scope not in scopes:
                scopes.append(scope)
            self._notice.waiting(wait, position if scope == "tenant" else 1)
        try:
            with wait:
                # Kurumun yeri platform beklenirken de tazelenir: kiranın tavanı kalan beklemeyi de içerir
                lease = await acquire(gate, key, limit, wait.left, self._limits.hold_s + wait.left, told)
        except Exception:
            log.warning("agent.code_gate_failed", exc_info=True)
            raise unavailable() from None
        if lease is None:
            raise _busy()
        return lease

    def _log(self, waited_s: float, outcome: str, scopes: list[str]) -> None:
        log.info("agent.code_queue", extra={"waited_ms": round(waited_s * 1000), "outcome": outcome,
                                            "scope": scopes[-1] if scopes else "none"})


def _busy() -> AppError:
    return AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")

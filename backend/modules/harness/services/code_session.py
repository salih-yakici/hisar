"""Bir koşunun kod çalıştırma alanı (ADR-042, CAK): tek kullanımlık; ilk kod aracında açılır, koşu yaşadıkça yenilenir,
koşu bitince kaydedilip kapanır.

- **Açılış koşuda tek uçuştur:** paralel çağrılar aynı açılışı bekler. Çalışma yerini en çok `HOLD_S` tutar, toplamı
  `OPEN_S`'yi aşamaz. Açık alan sınırı doluysa yer bırakılıp yeniden denenir. İkinci başarısız açılıştan sonra o koşuda
  yenisi denenmez.
- **Hiçbir alan sahipsiz kalmaz:** durdurulan ya da süresi dolan açılışın sonucu arkada beklenir ve kapatılır. Süreç
  çökerse yenilenmeyen alan sandbox-service'te kendiliğinden düşer.
- **Kapanış koşudan bağımsız görevdir:** istek iptal edilse de tamamlanır, cevap onu en çok `ANSWER_WAIT_S` bekler,
  kaydetme en çok `SAVE_S` sürer. Görev istek nesnesi ya da kullanıcı belirteci taşımaz.
- Alan koşu ortasında kaybolursa yenisi açılmaz ve kaydedilmez: boş alan önceki dosyaların üstüne yazmasın.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Coroutine
from contextvars import Context
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.log import job_id_var, request_id_var, tenant_id_var
from modules.harness.domain.gate import HEARTBEAT_S, OPEN_S
from modules.harness.ports import Sandbox
from modules.harness.services.code_queue import CodeQueue, Slot, Wait, unavailable
from modules.harness.services.workspace_files import WorkspaceFiles, save_failed
from modules.sandbox.contract import SandboxSession

log = logging.getLogger("hisar.agent")
HOLD_S = 15.0                        # açılışın çalışma yerini tuttuğu en uzun süre
FAILED_OPENS_MAX = 2                 # bir koşudaki başarısız açılış
ANSWER_WAIT_S = 60.0                 # cevabın kaydet + kapat işini beklediği en uzun süre
SAVE_S = 120.0                       # kaydetmenin kesin üst süresi
DRAIN_S = 8.0                        # süreç kapanırken beklenen (Docker'ın 10 sn'lik durdurma payı içinde)
_RUNNING: set[asyncio.Task[Any]] = set()        # koşudan bağımsız süren işler: başvuru tutulur, kapanışta beklenir


def _background(work: Coroutine[Any, Any, Any], context: Context | None = None) -> asyncio.Task[Any]:
    task = asyncio.get_running_loop().create_task(work, context=context)
    _RUNNING.add(task)
    task.add_done_callback(_finished)
    return task


def _log_context() -> Context:
    """Koşudan sonra da sürebilen işin bağlamı: isteğinki (kullanıcı belirteci, koşu ayarları) taşınmaz, yalnızca
    günlük kimlikleri geçer."""
    context = Context()
    for var in (request_id_var, tenant_id_var, job_id_var):
        context.run(var.set, var.get())
    return context


def detached(work: Coroutine[Any, Any, Any]) -> asyncio.Task[Any]:
    """Koşudan bağımsız iş; süreç kapanırken `drain` bekler."""
    return _background(work, _log_context())


def _finished(task: asyncio.Task[Any]) -> None:
    _RUNNING.discard(task)
    if not task.cancelled():
        task.exception()                         # sonucu bekleyen kalmamış olabilir; hata işin içinde loglandı


async def _abort(attempt: asyncio.Task[None]) -> None:
    """İptal edilen açılış alanını temizliğe bırakana kadar beklenir (kısa: sandbox yanıtı arkada beklenir)."""
    attempt.cancel()
    await asyncio.wait({attempt})


async def drain(wait_s: float = DRAIN_S) -> None:
    """Süreç kapanışı: süren kaydet + kapat işleri ve koşu ayrıntısı yazımları (KAY) süreli beklenir. Yetişmeyen alan
    ömrü dolunca düşer, yetişmeyen ayrıntı yazılmaz."""
    if _RUNNING:
        _, late = await asyncio.wait(set(_RUNNING), timeout=wait_s)
        if late:
            log.warning("agent.sandbox_drain_timeout", extra={"count": len(late)})


class CodeSession:
    def __init__(self, sandbox: Sandbox, tenant_id: UUID, queue: CodeQueue,
                 opener: Callable[[], Awaitable[SandboxSession]], fill: Callable[..., Awaitable[None]],
                 workspace: WorkspaceFiles | None) -> None:
        """`opener`: sandbox-service'te alan açar; `fill(oturum, restored=)`: girdileri ve teslim klasörünü
        hazırlar. `workspace`: sohbetin saklanan dosyaları; yoksa alan saklanmaz."""
        self._sandbox, self._tenant, self._queue = sandbox, tenant_id, queue
        self._opener, self._fill, self._workspace = opener, fill, workspace
        self.id: str | None = None                   # kullanıma hazır alan
        self.isolation: str | None = None
        self._opening: asyncio.Task[Any] | None = None
        self._opening_wait: Wait | None = None
        self._callers = 0
        self._spare: Slot | None = None              # açılıştan kalan çalışma yeri: açan çağrının komutu kullanır
        self._failed, self._lost, self._ended = 0, False, False
        self._keeper: asyncio.Task[Any] | None = None
        self._cleanups: set[asyncio.Task[Any]] = set()
        self._opened_at = 0.0

    async def ready(self, wait: Wait) -> Slot | None:
        """Alan hazır olunca döner; açılışın çalışma yeri hâlâ tutuluyorsa onunla (komut yeniden sıraya girmez)."""
        if self._lost or self._ended:
            raise unavailable()
        if self.id is not None:
            return None
        if self._opening is None:
            if self._failed >= FAILED_OPENS_MAX:
                raise unavailable()
            self._opening, self._opening_wait = _background(self._open(wait)), wait
        opening, shared = self._opening, self._opening_wait
        before = shared.used if shared is not None else 0.0
        self._callers += 1
        try:
            await asyncio.shield(opening)
            slot, self._spare = self._spare, None
            return slot
        finally:
            self._callers -= 1
            if shared is not None and shared is not wait:       # başkasının açılışını bekledi: süre ondan da düşer
                wait.charge(shared.used - before)
            if not self._callers:
                await self._drop_spare()

    def lose(self) -> None:
        """Alan sandbox-service'te kalmamış."""
        if not self._lost:
            self._lost = True
            log.warning("agent.sandbox_lost")

    async def close(self) -> None:
        """Kaydet + kapat; koşudan bağımsız. İlk bekleyişten önce başlar: iptal edilmiş kapsamda da çalışır."""
        if self._ended:
            return
        self._ended = True
        if self.id is not None or self._opening is not None or self._cleanups:
            await asyncio.wait({detached(self._end())}, timeout=ANSWER_WAIT_S)

    # --- açılış ---------------------------------------------------------------------------------------------------

    async def _open(self, wait: Wait) -> None:
        try:
            await self._opened(wait)
        except BaseException:
            self._queue.leave(wait)
            raise
        finally:
            self._opening = None

    async def _opened(self, wait: Wait) -> None:
        left, retry = float(OPEN_S), False
        while True:
            slot = await self._queue.enter(wait, announce=not retry)
            started = time.monotonic()
            attempt = asyncio.get_running_loop().create_task(self._attempt())
            try:
                await asyncio.wait({attempt}, timeout=min(HOLD_S, left))
                if not attempt.done():
                    await slot.release()
                    await asyncio.wait({attempt}, timeout=max(0.0, left - (time.monotonic() - started)))
                if not attempt.done():
                    raise unavailable()
                attempt.result()
            except AppError as exc:
                await _abort(attempt)
                await slot.release()
                left -= time.monotonic() - started
                if exc.code != "sandbox_busy" or left <= 0:
                    self._failed += 1
                    raise
                retry = True
                await self._queue.pause(wait)
                continue
            except BaseException:
                await _abort(attempt)
                await slot.release()
                raise
            self._queue.arrived(wait)
            self._spare = slot if slot.held else None
            if not self._callers:
                await self._drop_spare()
            return

    async def _attempt(self) -> None:
        """Alanı açar, dosyaları yerleştirir. Arşiv açılamazsa alan atılır, temizi açılır (yarım içerikle sürülmez)."""
        stored = await self._workspace.load() if self._workspace is not None else None
        while True:
            claim = asyncio.ensure_future(self._opener())
            try:
                opened = await asyncio.shield(claim)
            except asyncio.CancelledError:
                self._cleanup(self._discard(claim))
                raise
            started = time.monotonic()
            # Ömür claim anından işler: yenileme hemen başlar. Süren iş sayılmaz (`drain` beklemez), başvurusu `_keeper`
            self._keeper = keeper = asyncio.get_running_loop().create_task(self._keep_alive(opened.id),
                                                                           context=_log_context())
            try:
                if stored is not None and self._workspace is not None:
                    try:
                        await self._sandbox.unpack(self._tenant, opened.id, stored)
                    except AppError as exc:
                        self._workspace.give_up(exc.code)
                        stored = None
                        keeper.cancel()
                        self._cleanup(self._shut(opened.id))
                        continue
                await self._fill(opened.id, restored=stored is not None)
            except BaseException:
                keeper.cancel()
                self._cleanup(self._shut(opened.id))
                raise
            self.id, self.isolation, self._opened_at = opened.id, opened.isolation, started
            return

    async def _discard(self, claim: asyncio.Future[SandboxSession]) -> None:
        """Beklenmeyen açılışın sonucu: açıldıysa kapatılır."""
        try:
            opened = await claim
        except Exception:
            log.info("agent.sandbox_open_abandoned", exc_info=True)
            return
        await self._shut(opened.id)

    def _cleanup(self, work: Coroutine[Any, Any, None]) -> None:
        task = detached(work)
        self._cleanups.add(task)
        task.add_done_callback(self._cleanups.discard)

    async def _drop_spare(self) -> None:
        slot, self._spare = self._spare, None
        if slot is not None:
            await slot.release()

    # --- ömür ve kapanış --------------------------------------------------------------------------------------------

    async def _keep_alive(self, session: str) -> None:
        while True:
            await asyncio.sleep(HEARTBEAT_S)
            try:
                await self._sandbox.renew(self._tenant, session)
            except AppError as exc:
                if exc.code == "sandbox_session_not_found":
                    self.lose()
                    return
                log.warning("agent.sandbox_renew_failed", extra={"error_code": exc.code})
            except Exception:
                log.warning("agent.sandbox_renew_failed", exc_info=True)

    async def _end(self) -> None:
        if self._opening is not None:                # durduruldu: sıradaysa vazgeçilir, açılıyorsa sonucu beklenir
            self._opening.cancel()
            await asyncio.wait({self._opening})
        del self._opener, self._fill                 # istek nesnesine giden başvurular arkada süren işte tutulmaz (Y3)
        if self._cleanups:
            await asyncio.wait(set(self._cleanups), timeout=OPEN_S)
        if self.id is None:
            return
        try:
            await self._save(self.id)
        finally:
            if self._keeper is not None:
                self._keeper.cancel()
            await self._shut(self.id)
            log.info("agent.sandbox_closed", extra={
                "held_ms": round((time.monotonic() - self._opened_at) * 1000),
                "busy_ms": round(self._queue.busy_s * 1000)})

    async def _save(self, session: str) -> None:
        workspace = self._workspace
        if workspace is None or self._lost:
            return
        try:
            async with asyncio.timeout(SAVE_S):
                await workspace.save(lambda size: self._sandbox.pack(self._tenant, session, size),
                                     lambda data: self._sandbox.unpack(self._tenant, session, data))
        except TimeoutError:
            save_failed("timeout")
        except Exception:
            log.warning("agent.workspace_save_failed", extra={"code": "unexpected"}, exc_info=True)

    async def _shut(self, session: str) -> None:
        try:
            await self._sandbox.close(self._tenant, session)
        except AppError as exc:
            log.warning("agent.sandbox_close_failed", extra={"error_code": exc.code})
        except Exception:
            log.warning("agent.sandbox_close_failed", extra={"error_code": "unexpected"}, exc_info=True)

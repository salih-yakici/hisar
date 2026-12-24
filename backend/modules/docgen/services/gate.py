"""docgen-service'in iş kapısı (SM, security koşul 7): python-pptx / Pillow işi olay döngüsünü tıkamaz (`to_thread`) ve
süreç genelinde eş zamanlı iş sayısının tavanı vardır. Zaman aşımı iş parçacığını durdurmaz: kapının yeri iş gerçekten
bitince boşalır, bu yüzden süre aşımı tavanı delmez. Sırada beklemek de süreye sayılır.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from hisar_core.errors import AppError

log = logging.getLogger("hisar.docgen")

TIMEOUT = ("docgen_timeout", 504, "Sunum motoru süre sınırında yanıt veremedi; biraz sonra yeniden deneyin")


class WorkGate:
    def __init__(self, concurrency: int) -> None:
        self._slots = asyncio.Semaphore(concurrency)

    async def run[T](self, work: Callable[[], T], timeout_s: float, kind: str) -> T:
        """`work`'ü iş parçacığında koşar; sıra + iş `timeout_s`'i aşarsa `docgen_timeout` (iş arka planda biter)."""
        started = time.monotonic()
        try:
            await asyncio.wait_for(self._slots.acquire(), timeout_s)
        except TimeoutError:
            log.warning("docgen.busy", extra={"kind": kind, "timeout_s": timeout_s})
            raise AppError(*TIMEOUT) from None
        task = asyncio.ensure_future(asyncio.to_thread(work))

        def finished(done: asyncio.Future[T]) -> None:
            self._slots.release()
            if not done.cancelled():
                done.exception()                   # süre aşımından sonra biten işin hatası okunmuş sayılsın

        task.add_done_callback(finished)
        remaining = max(0.0, timeout_s - (time.monotonic() - started))
        try:
            return await asyncio.wait_for(asyncio.shield(task), remaining)
        except TimeoutError:
            log.warning("docgen.timeout", extra={"kind": kind, "timeout_s": timeout_s})
            raise AppError(*TIMEOUT) from None

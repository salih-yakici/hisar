"""Portal sohbetinin saklanan dosyaları (CAK, ADR-053): koşu açılırken arşiv depodan alana, biterken alandan depoya.

- Okunamayan, bozuk ya da sığmayan arşivde koşu boş alanla sürer ve **kaydetmez**: önceki kayıt korunur.
- Kaydederken depo yeniden okunur: açılıştakiyle aynıysa yazılır, değiştiyse (aynı sohbette başka koşu) var olanın
  üstüne yazmadan birleştirilir, açılışta varken şimdi yoksa sohbet silinmiştir, yazılmaz.
- Oku-birleştir-yaz konuşma başına kısa kilit altında; kilit alınamazsa yazılmaz.
- Açılışta okunan kayıt aynı içerikle yeniden yazılır: süpürücü son yazıma bakar, kayıt koşu sürerken silinmesin.
Günlükte yalnızca kod, boyut ve süre (§7.7)."""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from hashlib import sha256
from uuid import UUID, uuid5

from hisar_core.errors import AppError
from modules.harness.ports import FileStore, Gate
from modules.harness.services.gate_lease import acquire

log = logging.getLogger("hisar.agent")
LOCK_WAIT_S = 20.0                   # kaydederken kilit en çok bu kadar beklenir
REFRESH_WAIT_S = 2.0                 # açılışta: kilit doluysa kaydı o an yazan var, tazelemeye gerek yok
LOCK_HOLD_S = 120.0


def lock_key(tenant_id: UUID, conversation_id: UUID) -> UUID:
    return uuid5(tenant_id, str(conversation_id))


class WorkspaceFiles:
    def __init__(self, files: FileStore, lock: Gate, tenant_id: UUID, conversation_id: UUID, max_bytes: int) -> None:
        self._files, self._lock = files, lock
        self._tenant, self._conversation, self._max = tenant_id, conversation_id, max_bytes
        self._loaded: bytes | None = None
        self._digest: bytes | None = None            # açılıştaki kaydın özeti; None: kayıt yoktu
        self._read = False
        self.keeps = False                           # bu koşu kaydedebilir mi: ancak kayıt okunabildiyse

    async def load(self) -> bytes | None:
        """Açılacak arşiv (koşuda bir kez okunur); yoksa ya da okunamadıysa None."""
        if self._read:
            return self._loaded
        self._read = True
        try:
            async with self._locked(REFRESH_WAIT_S) as held:
                self._loaded = await self._files.read_workspace(self._tenant, self._conversation)
                self.keeps = True
                if self._loaded is None:
                    return None
                self._digest = _digest(self._loaded)
                if held:
                    await self._refresh(self._loaded)
        except AppError as exc:
            self.give_up(exc.code)
        return self._loaded

    def give_up(self, code: str) -> None:
        self._loaded, self.keeps = None, False
        log.warning("agent.workspace_restore_failed", extra={"code": code})

    async def save(self, pack: Callable[[int], Awaitable[bytes]], unpack: Callable[[bytes], Awaitable[None]]) -> None:
        if not self.keeps:
            return
        started = time.monotonic()
        try:
            data = await pack(self._max)
            async with self._locked(LOCK_WAIT_S) as held:
                if not held:
                    return save_failed("locked")
                now = await self._files.read_workspace(self._tenant, self._conversation)
                known, merged = self._digest is not None, now is not None and _digest(now) != self._digest
                if now is not None and merged:
                    await unpack(now)
                    data = await pack(self._max)
                    known, now = True, await self._files.read_workspace(self._tenant, self._conversation)
                if known and now is None:
                    return save_failed("deleted")
                await self._files.save_workspace(self._tenant, self._conversation, data)
        except AppError as exc:
            return save_failed(exc.code)
        log.info("agent.workspace_saved", extra={"bytes": len(data), "merged": merged,
                                                 "ms": round((time.monotonic() - started) * 1000)})

    async def _refresh(self, data: bytes) -> None:
        try:
            await self._files.save_workspace(self._tenant, self._conversation, data)
        except AppError as exc:
            save_failed(exc.code)                    # kayıt yerinde; yalnızca süresi yenilenmedi

    @asynccontextmanager
    async def _locked(self, wait_s: float) -> AsyncGenerator[bool]:
        try:
            lease = await acquire(self._lock, lock_key(self._tenant, self._conversation), 1, wait_s, LOCK_HOLD_S)
        except Exception:
            log.warning("agent.workspace_lock_failed", exc_info=True)
            lease = None
        try:
            yield lease is not None
        finally:
            if lease is not None:
                await lease.release()


def save_failed(code: str) -> None:
    log.warning("agent.workspace_save_failed", extra={"code": code})


def _digest(data: bytes) -> bytes:
    return sha256(data).digest()

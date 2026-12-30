"""Koşu ayrıntısının yazılması (KAY, ADR-112): cevabı bekletmeden, süreç içi ayrı görevde maskelenir ve kaydedilir.

Görev isteğin bağlamını (kullanıcı belirteci) taşımaz. Süreçte aynı anda tek koşunun metni maskelenir (K5), bekleyen iş
sayısı ve boyutu sınırlıdır. Maske yapılamazsa hiçbir içerik yazılmaz. Sonuç yalnızca içeriksiz sayaçta ve sabit kodlu
logda; istisna metni yazılmaz (sorgu parametresi içerik taşır)."""
from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from hisar_core import metrics
from hisar_core.limits import Limit
from hisar_core.log import is_secret_name
from modules.harness.contract import RUN_DETAIL_CHANNELS
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_detail import RunDetailLog, RunDetailStoreError, mask_texts, stored_steps
from modules.harness.domain.web_search import MaskingError
from modules.harness.ports import TenantLimits
from modules.harness.ports.run_detail import RunDetailStore, TextMasker
from modules.harness.services.code_session import detached

log = logging.getLogger("hisar.agent")
JOBS_MAX, CHARS_MAX = 32, 4_000_000     # süreçte bekleyen iş; aşılınca o koşunun ayrıntısı yazılmaz
MASK_S = 30.0                           # bir koşunun bütün maskesi (K5)


def _failed(stage: str, reason: str) -> None:
    log.warning("agent.run_detail_failed", extra={"stage": stage, "reason": reason})


class RunDetailRecorder:
    def __init__(self, masker: TextMasker, store: RunDetailStore) -> None:
        self._masker, self._store = masker, store
        self._jobs, self._chars, self._turn = 0, 0, asyncio.Lock()

    async def open(self, ctx: RunContext, limits: TenantLimits) -> RunDetailLog | None:
        """Koşunun günlüğü; kurum kapattıysa, form taslağında ve öteki kanallarda None."""
        tenant = ctx.caller.tenant_id
        if ctx.draft or ctx.channel not in RUN_DETAIL_CHANNELS or not await limits.get(
                tenant, Limit.RUN_DETAIL_ALLOWED):
            return None
        return RunDetailLog(await limits.get(tenant, Limit.RUN_DETAIL_TEXT_CHARS),
                            await limits.get(tenant, Limit.RUN_DETAIL_RUN_CHARS), is_secret_name)

    def submit(self, tenant_id: UUID, run_id: UUID, details: RunDetailLog) -> None:
        size = details.size
        if self._jobs >= JOBS_MAX or self._chars + size > CHARS_MAX:
            _failed("queue", "overloaded")
            metrics.observe_run_detail("overloaded")
            return
        self._jobs, self._chars = self._jobs + 1, self._chars + size
        detached(self._run(tenant_id, run_id, details, size))

    async def _run(self, tenant_id: UUID, run_id: UUID, details: RunDetailLog, size: int) -> None:
        try:
            async with self._turn:
                outcome = await self._write(tenant_id, run_id, details)
            metrics.observe_run_detail(outcome)
        except BaseException as exc:                # süreç kapandı ya da beklenmeyen hata: yine sayılır
            _failed("run", type(exc).__name__)
            metrics.observe_run_detail("store_failed")
            raise
        finally:
            self._jobs, self._chars = self._jobs - 1, self._chars - size

    async def _write(self, tenant_id: UUID, run_id: UUID, details: RunDetailLog) -> str:
        entries, truncated = details.fitted()
        texts = mask_texts(entries)
        try:
            async with asyncio.timeout(MASK_S):
                masked = await self._masker.mask(tenant_id, texts, details.text_chars) if texts else []
        except (MaskingError, TimeoutError) as exc:
            _failed("mask", exc.reason if isinstance(exc, MaskingError) else "run_timeout")
            return "mask_failed"
        steps = stored_steps(entries, dict(zip(texts, masked, strict=True)))
        try:
            saved = await self._store.save(tenant_id, run_id, steps, truncated=truncated)
        except RunDetailStoreError as exc:
            _failed("store", exc.reason)
            return "store_failed"
        return "written" if saved else "gone"

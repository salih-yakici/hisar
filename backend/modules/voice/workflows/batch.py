"""Toplu iş akışı (SES S5): voice-worker'da, `voice.batch` kuyruğu (kurum başına bölümlü).

1. Sahiplenme — adım: iş running olur, bekleyen kayıtların kimlikleri döner (iptal edildiyse boş).
2. Kayıt kayıt — adım: yazıya dök → transkripti depoya yaz → analiz (`BatchRunner.process`). Geçici hata (geçit,
   zaman aşımı) adımın yeniden denemesiyle; denemeler tükenirse kayıt başarısız, iş sürer. Bütçe ya da anahtar sorunu
   işi durdurur. İş akışı kurtarılınca biten kayıt atlanır (transkript depodaysa yeniden yazıya dökülmez).
3. Bitiş — adım: done (ya da durdurma koduyla failed); şifreli anahtar silinir.
DBOS'ta yalnızca kimlik ve sonuç kodu (§2); içerik ve hata metni yazılmaz.
"""
from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RECOVERY_MAX, RETRY_GPU
from modules.voice.contract import BATCH_CLASS, BATCH_WORKFLOW
from modules.voice.services.batch_service import BatchRunner, TransientBatchError

log = logging.getLogger("hisar.voice")


@DBOS.dbos_class(class_name=BATCH_CLASS)
class BatchWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.voice_service.worker) `launch`'tan önce kurulur; toplu iş çalıştırıcısı kurucuda."""

    def __init__(self, runner: BatchRunner) -> None:
        self._runner = runner
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_claim")
    async def _claim(self, tenant_id: str, batch_id: str) -> list[Any]:
        """Bekleyen kayıtların kimlikleri (yalnızca kimlik, §2)."""
        return await self._runner.claim(UUID(tenant_id), UUID(batch_id))

    @DBOS.step(name="_process", **RETRY_GPU, should_retry=lambda exc: isinstance(exc, TransientBatchError))
    async def _process(self, tenant_id: str, batch_id: str, item_id: str) -> str:
        try:
            return await self._runner.process(UUID(tenant_id), UUID(batch_id), UUID(item_id))
        except TransientBatchError:
            raise
        except Exception:
            log.exception("voice.batch_item_error", extra={"batch_id": batch_id, "item_id": item_id})
            await self._runner.fail_item(UUID(tenant_id), UUID(item_id), "batch_item_error")
            return "failed"

    @DBOS.step(name="_fail_item")
    async def _fail_item(self, tenant_id: str, item_id: str, code: str) -> None:
        await self._runner.fail_item(UUID(tenant_id), UUID(item_id), code)

    @DBOS.step(name="_finish")
    async def _finish(self, tenant_id: str, batch_id: str, code: str) -> str:
        return await self._runner.finish(UUID(tenant_id), UUID(batch_id), code or None)

    @DBOS.workflow(name=BATCH_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
    async def run_batch(self, tenant_id: str, batch_id: str) -> str:
        items = await self._claim(tenant_id, batch_id)
        if not items:
            return await self._finish(tenant_id, batch_id, "")       # iptal / yok: running değilse dokunmaz
        for item_id in items:
            try:
                outcome = await self._process(tenant_id, batch_id, item_id)
            except DBOSMaxStepRetriesExceeded:
                await self._fail_item(tenant_id, item_id, "batch_item_unavailable")
                continue
            if outcome == "canceled":
                return "canceled"
            if outcome.startswith("abort:"):
                log.warning("voice.batch_aborted", extra={"batch_id": batch_id, "code": outcome[6:]})
                return await self._finish(tenant_id, batch_id, outcome[6:])
        return await self._finish(tenant_id, batch_id, "")

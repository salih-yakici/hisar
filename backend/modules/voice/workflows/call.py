"""Sesli görüşme analizi akışı (SES S6b, ADR-089 ek 3): voice-worker'da, `voice.call` kuyruğu (kurum başına bölümlü).
Tek adım: `CallAnalyzer.analyze`. Geçici hata adımın yeniden denemesiyle; denemeler tükenirse analiz başarısız
(`call_analysis_unavailable`). DBOS'ta yalnızca kimlik ve sonuç kodu (§2); içerik ve hata metni yazılmaz."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RECOVERY_MAX, RETRY_GPU
from modules.voice.contract import CALL_CLASS, CALL_WORKFLOW
from modules.voice.services.call_service import CallAnalyzer, TransientCallError

log = logging.getLogger("hisar.voice")


@DBOS.dbos_class(class_name=CALL_CLASS)
class CallWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.voice_service.worker) `launch`'tan önce kurulur; görüşme analizcisi kurucuda."""

    def __init__(self, analyzer: CallAnalyzer) -> None:
        self._analyzer = analyzer
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_analyze", **RETRY_GPU, should_retry=lambda exc: isinstance(exc, TransientCallError))
    async def _analyze(self, tenant_id: str, call_id: str) -> str:
        try:
            return await self._analyzer.analyze(UUID(tenant_id), UUID(call_id))
        except TransientCallError:
            raise
        except Exception:
            log.exception("voice.call_analysis_error", extra={"call_id": call_id})
            return await self._analyzer.fail(UUID(tenant_id), UUID(call_id), "call_analysis_error")

    @DBOS.step(name="_fail")
    async def _fail(self, tenant_id: str, call_id: str, code: str) -> str:
        return await self._analyzer.fail(UUID(tenant_id), UUID(call_id), code)

    @DBOS.workflow(name=CALL_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
    async def analyze_call(self, tenant_id: str, call_id: str) -> str:
        try:
            return await self._analyze(tenant_id, call_id)
        except DBOSMaxStepRetriesExceeded:
            return await self._fail(tenant_id, call_id, "call_analysis_unavailable")

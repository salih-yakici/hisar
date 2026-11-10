"""Sesli görüşme analizi akışı (SES S6b, ADR-089 ek 3): voice-worker'da, `voice-call` kuyruğu (kurum başına bölümlü).
Tek adım: `CallAnalyzer.analyze`. Geçici hata adımın yeniden denemesiyle; denemeler tükenirse analiz başarısız
(`call_analysis_unavailable`). DBOS'ta yalnızca kimlik ve sonuç kodu (§2); içerik ve hata metni yazılmaz."""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from modules.voice.contract import CALL_WORKFLOW
from modules.voice.services.call_service import CallAnalyzer, TransientCallError

log = logging.getLogger("hisar.voice")
RECOVERY_MAX = 3
_analyzer: CallAnalyzer | None = None


def bind(analyzer: CallAnalyzer) -> None:
    """Süreç açılışında bağlanır (apps.voice_service.worker)."""
    global _analyzer
    _analyzer = analyzer


def _get() -> CallAnalyzer:
    if _analyzer is None:
        raise RuntimeError("görüşme analizi akışı bağlanmadı (apps.voice_service.worker)")
    return _analyzer


@DBOS.step(retries_allowed=True, max_attempts=4, interval_seconds=30, backoff_rate=2,
           should_retry=lambda exc: isinstance(exc, TransientCallError))
async def _analyze(tenant_id: str, call_id: str) -> str:
    try:
        return await _get().analyze(UUID(tenant_id), UUID(call_id))
    except TransientCallError:
        raise
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz; ayrıntı logda
        log.exception("voice.call_analysis_error", extra={"call_id": call_id})
        return await _get().fail(UUID(tenant_id), UUID(call_id), "call_analysis_error")


@DBOS.step()
async def _fail(tenant_id: str, call_id: str, code: str) -> str:
    return await _get().fail(UUID(tenant_id), UUID(call_id), code)


@DBOS.workflow(name=CALL_WORKFLOW, max_recovery_attempts=RECOVERY_MAX)
async def analyze_call(tenant_id: str, call_id: str) -> str:
    try:
        return await _analyze(tenant_id, call_id)
    except DBOSMaxStepRetriesExceeded:
        return await _fail(tenant_id, call_id, "call_analysis_unavailable")

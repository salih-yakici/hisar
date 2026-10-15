"""Doküman alma iş akışı (docs/06, ANAYASA §5, §8; H17).

1. Sahiplenme — DBOS transaction'ı: pending → processing (deneme +1). Sonucu kaydedilir; kurtarmada tekrar etmez.
2. İndeksleme — DBOS adımı: oku → ayrıştır → parçala → göm → parçalar ve durum tek işlemde. İçerik DBOS'a girmez,
   adımın sonucu yalnızca `Outcome`. Gömme yanıtsızsa DBOS adımı üstel geri çekilmeyle yeniden dener.
3. Denemeler tükenirse ya da beklenmeyen hata — DBOS transaction'ı: failed (`embedding_failed` /
   `processing_failed`). Adım beklenmeyen hatayı kendisi yakalar: hata metni DBOS'a yazılmaz, ayrıntı logda.

Kuyruk `ingest`, kiracı başına bölümlü (sözleşmedeki `ingest_job`). Takılı iş kurtarma ve yeniden kuyruğa koyma
DBOS'undur; süpürücü bunları yapmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import datasource
from modules.inference.contract import EmbeddingUnavailable
from modules.knowledge.adapters.pg_jobs import PgDocumentJobs
from modules.knowledge.contract import INGEST_WORKFLOW
from modules.knowledge.services.ingest_service import IngestService, Outcome
from modules.platform.contract import AuditLogFor

log = logging.getLogger("hisar.ingest")
EMBEDDING_FAILED, PROCESSING_FAILED = "embedding_failed", "processing_failed"   # dokümanın hata kodu (docs/03)
MAX_ATTEMPTS = 5                                  # gömme kesintisinde DBOS adımının deneme sayısı
_service: IngestService | None = None
_audit: AuditLogFor | None = None


def bind(service: IngestService, audit: AuditLogFor) -> None:
    """Süreç açılışında bağlanır (apps.ingest_worker.main); iş akışı adımları bu servisi ve denetim kaydını kullanır."""
    global _service, _audit
    _service, _audit = service, audit


def _jobs(tenant_id: str) -> PgDocumentJobs:
    if _audit is None:
        raise RuntimeError("ingest iş akışı bağlanmadı (apps.ingest_worker.main)")
    return PgDocumentJobs(datasource.session(), UUID(tenant_id), _audit)


@datasource.transaction
async def _claim(tenant_id: str, document_id: str, version: int) -> bool:
    return await _jobs(tenant_id).claim(UUID(document_id), version) is not None


@datasource.transaction
async def _fail(tenant_id: str, document_id: str, version: int, code: str) -> None:
    await _jobs(tenant_id).fail(UUID(document_id), version, code)


@DBOS.step(retries_allowed=True, max_attempts=MAX_ATTEMPTS, interval_seconds=15,
           backoff_rate=2, should_retry=lambda exc: isinstance(exc, EmbeddingUnavailable))
async def _index(tenant_id: str, document_id: str, version: int) -> str:
    if _service is None:
        raise RuntimeError("ingest iş akışı bağlanmadı (apps.ingest_worker.main)")
    try:
        return (await _service.index(UUID(tenant_id), UUID(document_id), version)).value
    except EmbeddingUnavailable:
        raise                                         # DBOS yeniden dener
    except Exception:  # noqa: BLE001 — hata metni DBOS'a yazılmaz (yalnızca kimlik, §2); ayrıntı logda
        log.exception("ingest.error", extra={"document_id": document_id, "version": version})
        return PROCESSING_FAILED


@DBOS.workflow(name=INGEST_WORKFLOW)
async def ingest_document(tenant_id: str, document_id: str, version: int) -> str:
    if not await _claim(tenant_id, document_id, version):
        return Outcome.SKIPPED.value                  # eski sürüm, silinmiş ya da başka iş aldı
    try:
        outcome = await _index(tenant_id, document_id, version)
    except DBOSMaxStepRetriesExceeded:
        outcome = EMBEDDING_FAILED
    if outcome in (EMBEDDING_FAILED, PROCESSING_FAILED):
        await _fail(tenant_id, document_id, version, outcome)
        log.warning("ingest.failed", extra={"document_id": document_id, "code": outcome})
        return Outcome.FAILED.value
    return outcome

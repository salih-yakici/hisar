"""Doküman alma iş akışı (docs/06, ANAYASA §5, §8; H17).

1. Sahiplenme — DBOS transaction'ı: pending → processing (deneme +1). Sonucu kaydedilir; kurtarmada tekrar etmez.
2. İndeksleme — DBOS adımı: oku → ayrıştır → parçala → göm → parçalar ve durum tek işlemde. İçerik DBOS'a girmez,
   adımın sonucu yalnızca `Outcome`. Gömme yanıtsızsa DBOS adımı üstel geri çekilmeyle yeniden dener.
3. Denemeler tükenirse ya da beklenmeyen hata — DBOS transaction'ı: failed (`embedding_failed` /
   `processing_failed`). Adım beklenmeyen hatayı kendisi yakalar: hata metni DBOS'a yazılmaz, ayrıntı logda.

Kuyruk `knowledge.ingest`, kiracı başına bölümlü (sözleşmedeki `ingest_job`). Takılı iş kurtarma ve yeniden kuyruğa
koyma DBOS'undur; süpürücü bunları yapmaz.
"""
from __future__ import annotations

import logging
from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from dbos._error import DBOSMaxStepRetriesExceeded

from hisar_core.durable import INSTANCE_NAME, RETRY_EMBEDDING, datasource
from modules.inference.contract import EmbeddingUnavailableError
from modules.knowledge.adapters.pg_jobs import PgDocumentJobs
from modules.knowledge.contract import INGEST_CLASS, INGEST_WORKFLOW
from modules.knowledge.services.ingest_service import IngestService, Outcome
from modules.platform.contract import AuditLogFor

log = logging.getLogger("hisar.ingest")
EMBEDDING_FAILED, PROCESSING_FAILED = "embedding_failed", "processing_failed"   # dokümanın hata kodu (docs/03)


def _jobs(tenant_id: str, audit: AuditLogFor) -> PgDocumentJobs:
    return PgDocumentJobs(datasource.session(), UUID(tenant_id), audit)


@datasource.transaction
async def _claim(tenant_id: str, document_id: str, version: int, *, audit: AuditLogFor) -> bool:
    return await _jobs(tenant_id, audit).claim(UUID(document_id), version) is not None


@datasource.transaction
async def _fail(tenant_id: str, document_id: str, version: int, code: str, *, audit: AuditLogFor) -> None:
    await _jobs(tenant_id, audit).fail(UUID(document_id), version, code)


@DBOS.dbos_class(class_name=INGEST_CLASS)
class IngestWorkflows(DBOSConfiguredInstance):
    """Bağlamada (apps.ingest_worker.main) `launch`'tan önce kurulur; indeksleme servisi ve denetim kaydı kurucuda
    (transaction'lar denetim kaydını açık argümanla alır, DBOS'a yazılmaz)."""

    def __init__(self, service: IngestService, audit: AuditLogFor) -> None:
        self._service, self._audit = service, audit
        super().__init__(INSTANCE_NAME)

    @DBOS.step(name="_index", **RETRY_EMBEDDING, should_retry=lambda exc: isinstance(exc, EmbeddingUnavailableError))
    async def _index(self, tenant_id: str, document_id: str, version: int) -> str:
        try:
            return (await self._service.index(UUID(tenant_id), UUID(document_id), version)).value
        except EmbeddingUnavailableError:
            raise                                         # DBOS yeniden dener
        except Exception:
            log.exception("ingest.error", extra={"document_id": document_id, "version": version})
            return PROCESSING_FAILED

    @DBOS.workflow(name=INGEST_WORKFLOW)
    async def ingest_document(self, tenant_id: str, document_id: str, version: int) -> str:
        if not await _claim(tenant_id, document_id, version, audit=self._audit):
            return Outcome.SKIPPED.value                  # eski sürüm, silinmiş ya da başka iş aldı
        try:
            outcome = await self._index(tenant_id, document_id, version)
        except DBOSMaxStepRetriesExceeded:
            outcome = EMBEDDING_FAILED
        if outcome in (EMBEDDING_FAILED, PROCESSING_FAILED):
            await _fail(tenant_id, document_id, version, outcome, audit=self._audit)
            log.warning("ingest.failed", extra={"document_id": document_id, "code": outcome})
            return Outcome.FAILED.value
        return outcome

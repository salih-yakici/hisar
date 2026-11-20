"""Alma hattı (docs/06): oku → ayrıştır → normalize/parçala → gömme → indeksle → ready.

İş akışının adımı (`workflows/ingest.py`): sahiplenme (pending → processing) iş akışında DBOS
transaction'ıdır; bu servis sahiplenilmiş sürümü indeksler. İçerik (metin, gömme) DBOS'a girmez: okuma, gömme ve
yazma tek adımda, adımın sonucu yalnızca `Outcome`. Gömme kesintisi `EmbeddingUnavailable` olarak yükselir; yeniden
denemeyi DBOS adımı yapar. Parçalar ve durum tek işlemde yazılır: yarım indeks olmaz, adım tekrar koşarsa
(kurtarma) sürüm ve durum denetimi ikinci yazımı engeller. Gömme platform maliyetidir (ADR-009 istisnası).
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.archive import ArchiveTooLarge, bounds_from, check_archive
from hisar_core.limits import Limit
from modules.knowledge.domain.chunking import chunk, embedding_input
from modules.knowledge.domain.documents.blocks import ParseError
from modules.knowledge.domain.documents.parsers import parse
from modules.knowledge.domain.documents.types import detect
from modules.knowledge.ports import (
    ClaimedDocument,
    Embedder,
    LoadGauge,
    ObjectStore,
    TenantJobScope,
    TenantLimits,
)

log = logging.getLogger("hisar.ingest")


class Outcome(StrEnum):
    READY = "ready"
    FAILED = "failed"
    SKIPPED = "skipped"       # eski sürüm / silinmiş / başkası aldı


@dataclass(frozen=True)
class Throttle:
    """Sohbet her zaman öncelikli (docs/11 › GPU rekabeti)."""
    batch_size: int
    pause_ms: int
    pause_queue_depth: int
    max_waits: int = 60          # kuyruk hiç boşalmazsa en çok ~5 dk bekle, sonra devam
    wait_s: float = 5.0


class IngestService:
    def __init__(self, scope: TenantJobScope, store: ObjectStore, embedder: Embedder, gauge: LoadGauge,
                 limits: TenantLimits, throttle: Throttle) -> None:
        self._scope, self._store, self._embedder, self._gauge = scope, store, embedder, gauge
        self._limits, self._throttle = limits, throttle

    async def index(self, tenant_id: UUID, document_id: UUID, version: int) -> Outcome:
        """Sahiplenilmiş (processing) sürümü indeksler. Gömme yanıtsızsa `EmbeddingUnavailable` yükselir."""
        async with self._scope(tenant_id) as jobs:
            doc = await jobs.claimed(document_id, version)
        if doc is None:
            log.info("ingest.skipped", extra={"document_id": str(document_id), "version": version})
            return Outcome.SKIPPED
        try:
            return await self._run(tenant_id, doc)
        except ParseError as exc:
            await self._fail(tenant_id, doc, exc.code, detail=exc.detail)
            return Outcome.FAILED

    async def _run(self, tenant_id: UUID, doc: ClaimedDocument) -> Outcome:
        import io

        data = await self._store.read(doc.object_key)
        doc_type = detect(doc.filename, io.BytesIO(data))
        if doc_type is None:
            raise ParseError("parse_failed", "tür doğrulanamadı")
        limits = await self._limits.effective(tenant_id)
        try:
            check_archive(data, bounds_from(limits))                     # zip bombası: açmadan önce
        except ArchiveTooLarge as exc:
            raise ParseError("archive_too_large", exc.detail) from None
        parsed = await asyncio.to_thread(parse, doc_type, data)        # CPU işi: döngüyü kilitlemesin
        chunks = chunk(parsed.blocks)
        if not chunks:
            raise ParseError("empty_document")

        async with self._scope(tenant_id) as jobs:
            existing = await jobs.index.count_active(exclude_document=doc.id)
        if existing + len(chunks) > limits[Limit.CHUNKS_PER_TENANT]:
            raise ParseError("chunk_limit_reached")

        embeddings: list[list[float]] = []
        texts = [embedding_input(c) for c in chunks]
        for start in range(0, len(texts), self._throttle.batch_size):
            await self._wait_for_capacity()
            embeddings += await self._embedder.embed(texts[start:start + self._throttle.batch_size], tenant_id, doc.id)
            await asyncio.sleep(self._throttle.pause_ms / 1000)

        # Parçalar, eski sürümünkilerin silinmesi ve durum ready — TEK işlemde
        async with self._scope(tenant_id) as jobs:
            locked = await jobs.lock_processing(doc)
            if locked is not None:
                await jobs.index.replace(doc.id, doc.collection_id, doc.version, locked.acl_groups, chunks,
                                         embeddings, self._embedder.model, active=locked.active)
                await jobs.mark_ready(doc, parsed.page_count, len(chunks))
        if locked is None:
            log.info("ingest.superseded", extra={"document_id": str(doc.id), "version": doc.version})
            return Outcome.SKIPPED
        await self._drop_old_versions(tenant_id, doc)
        log.info("ingest.ready", extra={"document_id": str(doc.id), "version": doc.version, "chunks": len(chunks),
                                        "pages": parsed.page_count})
        return Outcome.READY

    async def _wait_for_capacity(self) -> None:
        for _ in range(self._throttle.max_waits):
            depth = await self._gauge.queue_depth()
            if depth is None or depth <= self._throttle.pause_queue_depth:
                return
            await asyncio.sleep(self._throttle.wait_s)

    async def _fail(self, tenant_id: UUID, doc: ClaimedDocument, code: str, detail: str = "") -> None:
        async with self._scope(tenant_id) as jobs:
            await jobs.fail(doc.id, doc.version, code)
        log.warning("ingest.failed", extra={"document_id": str(doc.id), "code": code, "detail": detail})

    async def _drop_old_versions(self, tenant_id: UUID, doc: ClaimedDocument) -> None:
        """Yeni sürüm ready: eski sürüm nesneleri gereksiz. Başarısızsa süpürücü toplar."""
        try:
            objects = await self._store.document_objects(tenant_id)
            keys = [k for k in objects.get(doc.id, (None, []))[1] if k != doc.object_key]
            if keys:
                await self._store.delete(keys)
        except Exception:  # noqa: BLE001 — temizlik işi ana sonucu bozmaz
            log.warning("storage.cleanup_deferred", extra={"document_id": str(doc.id)}, exc_info=True)

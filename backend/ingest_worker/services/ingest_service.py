"""Alma hattı (docs/06): oku → ayrıştır → normalize/parçala → gömme → indeksle → ready.

Saga / süreç yöneticisi (ANAYASA §5): durum alanı + idempotent adımlar + Arq yeniden denemesi. Parçalar ve
durum tek işlemde yazılır: yarım indeks olmaz. Gömme platform maliyetidir (ADR-009 istisnası).
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from hisar_core.documents.archive import ArchiveTooLarge, bounds_from, check_archive
from hisar_core.documents.blocks import ParseError
from hisar_core.documents.parsers import parse
from hisar_core.documents.types import detect
from hisar_core.limits import Limit
from ingest_worker.domain.chunking import chunk, embedding_input
from ingest_worker.ports import (
    ClaimedDocument,
    Embedder,
    EmbeddingUnavailable,
    Limits,
    LoadGauge,
    ObjectStore,
    TenantJobScope,
)

log = logging.getLogger("hisar.ingest")


class Outcome(StrEnum):
    READY = "ready"
    FAILED = "failed"
    SKIPPED = "skipped"       # eski sürüm / silinmiş / başkası aldı
    RETRY = "retry"


class RetryLater(Exception):
    def __init__(self, delay_s: int) -> None:
        super().__init__(delay_s)
        self.delay_s = delay_s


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
                 limits: Limits, throttle: Throttle, max_attempts: int) -> None:
        self._scope, self._store, self._embedder, self._gauge = scope, store, embedder, gauge
        self._limits, self._throttle, self._max_attempts = limits, throttle, max_attempts

    async def process(self, tenant_id: UUID, document_id: UUID, version: int) -> Outcome:
        async with self._scope(tenant_id) as jobs:
            doc = await jobs.claim(document_id, version)
        if doc is None:
            log.info("ingest.skipped", extra={"document_id": str(document_id), "version": version})
            return Outcome.SKIPPED
        try:
            return await self._run(tenant_id, doc)
        except ParseError as exc:
            await self._fail(tenant_id, doc, exc.code, detail=exc.detail)
            return Outcome.FAILED
        except EmbeddingUnavailable:
            if doc.attempts >= self._max_attempts:
                await self._fail(tenant_id, doc, "embedding_failed")
                return Outcome.FAILED
            async with self._scope(tenant_id) as jobs:
                await jobs.back_to_pending(doc)
            log.warning("ingest.retry", extra={"document_id": str(doc.id), "attempt": doc.attempts})
            raise RetryLater(delay_s=min(300, 15 * 2 ** doc.attempts)) from None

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
            existing = await jobs.active_chunk_count(exclude_document=doc.id)
        if existing + len(chunks) > limits[Limit.CHUNKS_PER_TENANT]:
            raise ParseError("chunk_limit_reached")

        embeddings: list[list[float]] = []
        texts = [embedding_input(c) for c in chunks]
        for start in range(0, len(texts), self._throttle.batch_size):
            await self._wait_for_capacity()
            embeddings += await self._embedder.embed(texts[start:start + self._throttle.batch_size], tenant_id, doc.id)
            await asyncio.sleep(self._throttle.pause_ms / 1000)

        async with self._scope(tenant_id) as jobs:
            done = await jobs.complete(doc, chunks, embeddings, parsed.page_count, self._embedder.model)
        if not done:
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
            await jobs.fail(doc, code)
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

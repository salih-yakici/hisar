from __future__ import annotations

import hashlib
import logging
from typing import BinaryIO
from uuid import UUID, uuid4

from hisar_core.archive import ArchiveTooLarge, bounds_from, check_archive
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.knowledge.contract import (
    DocumentContent,
    DocumentStatus,
    ListedDocument,
    UploadResult,
    audit_actor,
    can_view,
    clean_filename,
    ingest_job,
    is_manager,
)
from modules.knowledge.domain.collection import without_overlap
from modules.knowledge.domain.documents.keys import document_prefix, object_key
from modules.knowledge.domain.documents.types import MIME, detect
from modules.knowledge.ports import IngestQueue, KnowledgeScope, RateLimiter, RawDocuments

log = logging.getLogger("hisar.documents")
IDEMPOTENCY_SCOPE = "documents.upload"


def sha256_of(file: BinaryIO) -> str:
    file.seek(0)
    digest = hashlib.sha256()
    for block in iter(lambda: file.read(1 << 20), b""):
        digest.update(block)
    file.seek(0)
    return digest.hexdigest()


class DocumentsService:
    """`Documents` sözleşmesinin uygulaması: yükleme ve yaşam döngüsü (docs/03, docs/02). Sıra: nesne → DB + iş
    (aynı transaction, kilitli sürüm denetimi). İş doküman satırıyla birlikte kuyruğa girer (DBOS, H17): biri
    yazılıp diğeri kaybolamaz. Nesne yazılıp DB başarısız olursa kalan yetim nesneyi nesne süpürmesi toplar."""

    def __init__(self, scope: KnowledgeScope, store: RawDocuments, queue: IngestQueue, limiter: RateLimiter,
                 view_max_sections: int = 2000) -> None:
        self._view_max = view_max_sections
        self._scope, self._store, self._queue, self._limiter = scope, store, queue, limiter

    async def list(self, actor: Principal, collection_id: UUID) -> list[ListedDocument]:
        async with self._scope(actor.tenant_id) as uow:
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            documents = await uow.documents.list(collection_id)
        pending = [(d.id, d.version) for d in documents if d.status is DocumentStatus.PENDING]
        try:
            positions = await self._queue.positions(pending)
        except AppError:
            positions = {}        # sıra bilgisi yoksa liste yine döner
        return [ListedDocument(d, positions.get((d.id, d.version))) for d in documents]

    async def upload_ceiling(self, actor: Principal) -> int:
        async with self._scope(actor.tenant_id) as uow:
            return (await uow.effective_limits())[Limit.DOCUMENT_MAX_BYTES]

    async def upload(self, actor: Principal, collection_id: UUID, raw_filename: str | None, file: BinaryIO,
                     size: int, idempotency_key: str | None) -> UploadResult:
        actor.require(Perm.COLLECTIONS_MANAGE)
        filename = clean_filename(raw_filename)
        doc_type = detect(filename, file)
        if doc_type is None:
            raise AppError("unsupported_document_type", 415,
                           "Desteklenen türler: PDF, DOCX, XLSX, PPTX, HTML, MD, TXT (uzantı ve içerik uyuşmalı)")
        digest = sha256_of(file)

        async with self._scope(actor.tenant_id) as uow:
            collection = await uow.collections.get(collection_id)
            if collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Koleksiyon bulunamadı")
            limits = await uow.effective_limits()
            if size > limits[Limit.DOCUMENT_MAX_BYTES]:
                raise AppError("document_too_large", 413, f"Dosya en fazla {limits[Limit.DOCUMENT_MAX_BYTES]} bayt")
            _check_archive(file, limits)
            existing = await uow.documents.get_by_filename(collection_id, filename)
            if existing is not None and existing.sha256 == digest:
                return UploadResult(existing, replaced=False, unchanged=True)
            if existing is None and await uow.documents.count_in_collection(collection_id) >= \
                    limits[Limit.DOCUMENTS_PER_COLLECTION]:
                raise AppError("document_limit_reached", 409,
                               f"Koleksiyon doküman sınırı ({limits[Limit.DOCUMENTS_PER_COLLECTION]}) dolu")
            if idempotency_key:
                fingerprint = hashlib.sha256(f"{collection_id}|{filename}|{digest}".encode()).hexdigest()
                stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
                if stored is not None:
                    replayed = await uow.documents.get(UUID(stored["document_id"]))
                    if replayed is None:
                        raise AppError("not_found", 404, "Doküman bulunamadı")
                    return UploadResult(replayed, stored["replaced"], unchanged=False)

        try:
            allowed = await self._limiter.hit(f"upload:{actor.tenant_id}", limits[Limit.UPLOAD_PER_HOUR], 3600)
        except Exception:
            await self._release(actor, idempotency_key)        # sayaç yoksa anahtar "sürüyor"da kalmasın
            raise
        if not allowed:
            await self._release(actor, idempotency_key)
            raise AppError("rate_limited", 429, "Saatlik yükleme sınırı doldu")

        document_id = existing.id if existing else uuid4()
        version = existing.version + 1 if existing else 1
        key = object_key(actor.tenant_id, collection_id, document_id, version)
        mime = MIME[doc_type]
        try:
            await self._store.put(key, file, size, mime)
            async with self._scope(actor.tenant_id) as uow:
                if existing is None:
                    await uow.documents.create(document_id, collection_id, filename, mime, key, size, digest,
                                               _user_id(actor))
                else:
                    locked = await uow.documents.get_by_filename(collection_id, filename, lock=True)
                    if locked is None or locked.version != existing.version:
                        raise AppError("document_conflict", 409, "Doküman bu sırada değişti; tekrar dene")
                    await uow.documents.new_version(document_id, existing.version, mime, key, size, digest,
                                                    _user_id(actor))
                await uow.audit.append("document.uploaded", resource=str(document_id), actor_type=audit_actor(actor),
                                       detail={"by": actor.subject, "collection_id": str(collection_id),
                                               "version": version, "size_bytes": size, "type": doc_type.value})
                if idempotency_key:
                    await uow.idempotency.complete(IDEMPOTENCY_SCOPE, idempotency_key,
                                                   {"document_id": str(document_id), "replaced": existing is not None})
                await uow.jobs.enqueue(ingest_job(actor.tenant_id, document_id, version))
                document = await uow.documents.get(document_id)
        except Exception:
            await self._release(actor, idempotency_key)
            raise
        assert document is not None
        return UploadResult(document, replaced=existing is not None, unchanged=False)

    async def content(self, actor: Principal, document_id: UUID) -> DocumentContent:
        """İndekslenmiş metin (başlık + sayfa). Koleksiyonu göremeyen için yok; member yalnızca kendi
        gruplarının görebildiği parçaları görür — arama ve asistanla aynı kural."""
        async with self._scope(actor.tenant_id) as uow:
            document = await uow.documents.get(document_id)
            collection = await uow.collections.get(document.collection_id) if document else None
            if document is None or collection is None or not can_view(actor, collection):
                raise AppError("not_found", 404, "Doküman bulunamadı")
            groups = None if is_manager(actor) else actor.groups
            rows = await uow.documents.sections(document_id, groups, self._view_max + 1)
        return DocumentContent(document, tuple(without_overlap(rows[:self._view_max])),
                               truncated=len(rows) > self._view_max)

    async def delete(self, actor: Principal, document_id: UUID) -> None:
        actor.require(Perm.COLLECTIONS_MANAGE)
        async with self._scope(actor.tenant_id) as uow:
            document = await uow.documents.get(document_id)
            if document is None:
                raise AppError("not_found", 404, "Doküman bulunamadı")
            await uow.documents.delete(document_id)          # parçalar aynı işlemde: aramadan hemen çıkar
            await uow.audit.append("document.deleted", resource=str(document_id), actor_type=audit_actor(actor),
                                   detail={"by": actor.subject, "collection_id": str(document.collection_id),
                                           "version": document.version})
        try:
            await self._store.delete_prefix(document_prefix(actor.tenant_id, document.collection_id, document_id))
        except AppError:
            log.warning("storage.delete_deferred", extra={"document_id": str(document_id)})

    async def _release(self, actor: Principal, idempotency_key: str | None) -> None:
        if idempotency_key:
            async with self._scope(actor.tenant_id) as uow:
                await uow.idempotency.release(IDEMPOTENCY_SCOPE, idempotency_key)


def _user_id(actor: Principal) -> UUID | None:
    return None    # Principal kullanıcı kimliği taşımıyor (2. tur Y11, 1.3 sonu); yükleyen audit'te subject ile


def _check_archive(file: BinaryIO, limits) -> None:
    """Zip bombası (docx/xlsx/pptx): yalnızca merkez dizin okunur; işçi aynı denetimi tekrar yapar."""
    file.seek(0)
    try:
        check_archive(file, bounds_from(limits))
    except ArchiveTooLarge as exc:
        raise AppError("archive_too_large", 413, f"Dosya açıldığında çok büyük: {exc.detail}") from None
    finally:
        file.seek(0)

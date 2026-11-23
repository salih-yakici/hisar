from __future__ import annotations

import hashlib
import logging
from collections.abc import Mapping
from typing import BinaryIO
from uuid import UUID, uuid4

from hisar_core.archive import ArchiveTooLargeError, bounds_from, check_archive
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.ratelimit import PER_HOUR, RateBucket
from hisar_core.resource_access import Level
from modules.knowledge.contract import (
    Document,
    DocumentContent,
    DocumentStatus,
    ListedDocument,
    UploadResult,
    audit_actor,
    clean_filename,
    ingest_job,
    require_active,
    require_level,
)
from modules.knowledge.domain.collection import without_overlap
from modules.knowledge.domain.documents.keys import document_prefix, object_key
from modules.knowledge.domain.documents.types import MIME, detect
from modules.knowledge.ports import IngestQueue, KnowledgeScope, KnowledgeUnit, RateLimiter, RawDocuments

log = logging.getLogger("hisar.documents")
IDEMPOTENCY_SCOPE = "documents.upload"
UPLOAD_BUCKET = RateBucket("upload", PER_HOUR, "upload_per_hour")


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
            require_level(actor, await uow.collections.get(collection_id), Level.VIEW)       # YT3: görür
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
        filename = clean_filename(raw_filename)
        doc_type = detect(filename, file)
        if doc_type is None:
            raise AppError("unsupported_document_type", 415,
                           "Desteklenen türler: PDF, DOCX, XLSX, PPTX, HTML, MD, TXT (uzantı ve içerik uyuşmalı)")
        digest = sha256_of(file)

        async with self._scope(actor.tenant_id) as uow:
            require_active(require_level(actor, await uow.collections.get(collection_id), Level.EDIT))   # düzenler
            limits = await uow.effective_limits()
            if size > limits[Limit.DOCUMENT_MAX_BYTES]:
                raise AppError("document_too_large", 413, f"Dosya en fazla {limits[Limit.DOCUMENT_MAX_BYTES]} bayt")
            _check_archive(file, limits)
            existing = await uow.documents.get_by_filename(collection_id, filename)
            if existing is not None and existing.deleted_at is not None:
                raise AppError("document_in_trash", 409,
                               "Bu adla bir doküman Silinenler'de; önce geri al ya da kalıcı sil")
            if existing is not None and existing.sha256 == digest:
                return UploadResult(existing, replaced=False, unchanged=True)
            if existing is None and await uow.documents.count_in_collection(collection_id) >= \
                    limits[Limit.DOCUMENTS_PER_COLLECTION]:
                raise AppError("document_limit_reached", 409,
                               f"Koleksiyon doküman sınırı ({limits[Limit.DOCUMENTS_PER_COLLECTION]}) dolu")
            if idempotency_key:
                replayed = await _replay(uow, idempotency_key, f"{collection_id}|{filename}|{digest}")
                if replayed is not None:
                    return replayed

        await self._throttle(actor, idempotency_key, limits[Limit.UPLOAD_PER_HOUR])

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

    async def _throttle(self, actor: Principal, idempotency_key: str | None, per_hour: int) -> None:
        try:
            allowed = await self._limiter.hit(UPLOAD_BUCKET.key(actor.tenant_id), per_hour, UPLOAD_BUCKET.window_s)
        except Exception:
            await self._release(actor, idempotency_key)        # sayaç yoksa anahtar "sürüyor"da kalmasın
            raise
        if not allowed:
            await self._release(actor, idempotency_key)
            raise AppError("rate_limited", 429, "Saatlik yükleme sınırı doldu")

    async def content(self, actor: Principal, document_id: UUID) -> DocumentContent:
        """İndekslenmiş metin (başlık + sayfa): `görür` kademesi (YT3). Doküman düzeyi ACL yok — parçalar
        koleksiyonun kademelerini taşır, görebilen dokümanın tamamını görür."""
        async with self._scope(actor.tenant_id) as uow:
            document = await uow.documents.get(document_id)
            collection = await uow.collections.get(document.collection_id) if document else None
            require_level(actor, collection, Level.VIEW, "Doküman")
            assert document is not None
            if document.deleted_at is not None:
                raise AppError("not_found", 404, "Doküman bulunamadı")
            rows = await uow.documents.sections(document_id, None, self._view_max + 1)
        return DocumentContent(document, tuple(without_overlap(rows[:self._view_max])),
                               truncated=len(rows) > self._view_max)

    async def delete(self, actor: Principal, document_id: UUID, *, purge: bool = False) -> None:
        """Varsayılan Silinenler'e (YT3 K12 c, `düzenler`): parçalar aramadan hemen çıkar, kayıt ve ham dosya
        `deleted_retention_days` gün durur, geri alınır. `purge`: hemen kalıcı (KVKK imhası, K13) — yalnızca modül
        izni `knowledge.collections.delete`; doküman, parçalar ve ham dosya gider ("indeksten de silindi")."""
        async with self._scope(actor.tenant_id) as uow:
            document = await uow.documents.get(document_id)
            collection = await uow.collections.get(document.collection_id) if document else None
            if not purge:
                require_level(actor, collection, Level.EDIT, "Doküman")                      # düzenler
                assert document is not None
                if document.deleted_at is not None:
                    return
                await uow.documents.soft_delete(document_id, actor.subject)
                await uow.audit.append("document.trashed", resource=str(document_id), actor_type=audit_actor(actor),
                                       detail={"by": actor.subject, "collection_id": str(document.collection_id),
                                               "version": document.version})
                return
            require_level(actor, collection, Level.USE, "Doküman")                            # 404 önce
            actor.require(Perm.COLLECTIONS_DELETE)
            assert document is not None
            await uow.documents.delete(document_id)          # parçalar aynı işlemde: aramadan hemen çıkar
            await uow.audit.append("document.deleted", resource=str(document_id), actor_type=audit_actor(actor),
                                   detail={"by": actor.subject, "collection_id": str(document.collection_id),
                                           "version": document.version, "purged": True,
                                           "from_trash": document.deleted_at is not None})
        try:
            await self._store.delete_prefix(document_prefix(actor.tenant_id, document.collection_id, document_id))
        except AppError:
            log.warning("storage.delete_deferred", extra={"document_id": str(document_id)})

    async def trash(self, actor: Principal, collection_id: UUID) -> tuple[list[Document], int]:
        async with self._scope(actor.tenant_id) as uow:
            require_level(actor, await uow.collections.get(collection_id), Level.VIEW)
            return await uow.documents.trash(collection_id), \
                (await uow.effective_limits())[Limit.DELETED_RETENTION_DAYS]

    async def restore(self, actor: Principal, document_id: UUID) -> Document:
        async with self._scope(actor.tenant_id) as uow:
            document = await uow.documents.get(document_id)
            collection = await uow.collections.get(document.collection_id) if document else None
            require_level(actor, collection, Level.EDIT, "Doküman")
            assert document is not None
            if document.deleted_at is not None:
                await uow.documents.restore(document_id)
                await uow.audit.append("document.restored", resource=str(document_id),
                                       actor_type=audit_actor(actor),
                                       detail={"by": actor.subject, "collection_id": str(document.collection_id),
                                               "version": document.version})
            restored = await uow.documents.get(document_id)
        assert restored is not None
        return restored

    async def _release(self, actor: Principal, idempotency_key: str | None) -> None:
        if idempotency_key:
            async with self._scope(actor.tenant_id) as uow:
                await uow.idempotency.release(IDEMPOTENCY_SCOPE, idempotency_key)


def _user_id(actor: Principal) -> UUID | None:
    return None    # Principal kullanıcı kimliği taşımıyor (2. tur Y11, 1.3 sonu); yükleyen audit'te subject ile


def _check_archive(file: BinaryIO, limits: Mapping[Limit, int]) -> None:
    """Zip bombası (docx/xlsx/pptx): yalnızca merkez dizin okunur; işçi aynı denetimi tekrar yapar."""
    file.seek(0)
    try:
        check_archive(file, bounds_from(limits))
    except ArchiveTooLargeError as exc:
        raise AppError("archive_too_large", 413, f"Dosya açıldığında çok büyük: {exc.detail}") from None
    finally:
        file.seek(0)


async def _replay(uow: KnowledgeUnit, idempotency_key: str, request: str) -> UploadResult | None:
    """Aynı `Idempotency-Key`: anahtar ayrılır; daha önce tamamlanmışsa kaydedilen sonuç döner."""
    fingerprint = hashlib.sha256(request.encode()).hexdigest()
    stored = await uow.idempotency.reserve(IDEMPOTENCY_SCOPE, idempotency_key, fingerprint)
    if stored is None:
        return None
    replayed = await uow.documents.get(UUID(stored["document_id"]))
    if replayed is None:
        raise AppError("not_found", 404, "Doküman bulunamadı")
    return UploadResult(replayed, stored["replaced"], unchanged=False)

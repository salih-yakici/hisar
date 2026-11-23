"""Genel RAG API'si (M2 adım 6; ANAYASA §2 "RAG as a Service"): müşterinin API anahtarıyla koleksiyon, doküman ve
arama. Kurallar portalla aynı servislerde (yükleme, sınırlar, denetim, idempotency); bu katman yalnızca kapsamı
daraltır (K1 a): anahtar yalnızca `api_visible` koleksiyonları görür, görmediği → 404 (varlık sızmaz). Arama
grupsuz (anahtarın grubu yok) ve sorgu gömmesi anahtarın kendisiyle (harcama kuruma, ADR-009)."""
from __future__ import annotations

from collections.abc import Callable
from typing import BinaryIO
from uuid import UUID

from hisar_core.errors import AppError, Shared
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from modules.knowledge.contract import SEARCH_BUCKET, Collection, Document, ListedDocument, UploadResult, api_visible
from modules.knowledge.domain.search import ALL_LISTS, Hit, SearchQuery, clean_query
from modules.knowledge.ports import KnowledgeScope, RateLimiter
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.knowledge.services.search_service import SearchService
from modules.platform.contract import ApiKeyIdentity

_NOT_FOUND = "Koleksiyon bulunamadı"


def api_principal(identity: ApiKeyIdentity) -> Principal:
    """Anahtar yönetici gibi yazar ama yalnızca API'ye açık koleksiyonlarda (bu katman daraltır); grubu yok."""
    return Principal(identity.tenant_id, Actor.API_KEY, f"api:{identity.alias or identity.team_id}", Role.ADMIN, ())


class RagApi:
    def __init__(self, scope: KnowledgeScope, collections: CollectionsService, documents: DocumentsService,
                 search: Callable[[str], SearchService], limiter: RateLimiter) -> None:
        self._scope, self._collections, self._documents = scope, collections, documents
        self._search, self._limiter = search, limiter

    async def list_collections(self, identity: ApiKeyIdentity) -> list[Collection]:
        return [c for c in await self._collections.list(api_principal(identity)) if api_visible(c)]

    async def create_collection(self, identity: ApiKeyIdentity, name: str, description: str | None) -> Collection:
        """API'den açılan koleksiyon API'ye açık ve grupsuzdur."""
        return await self._collections.create(api_principal(identity), name, description, [], api_access=True)

    async def list_documents(self, identity: ApiKeyIdentity, collection_id: UUID) -> list[ListedDocument]:
        await self._open(identity, collection_id)
        return await self._documents.list(api_principal(identity), collection_id)

    async def upload(self, identity: ApiKeyIdentity, collection_id: UUID, filename: str | None, file: BinaryIO,
                     size: int, idempotency_key: str | None) -> UploadResult:
        await self._open(identity, collection_id)
        return await self._documents.upload(api_principal(identity), collection_id, filename, file, size,
                                            idempotency_key)

    async def get_document(self, identity: ApiKeyIdentity, document_id: UUID) -> Document:
        async with self._scope(identity.tenant_id) as unit:
            document = await unit.documents.get(document_id)
            collection = await unit.collections.get(document.collection_id) if document else None
        if document is None or document.deleted_at is not None or collection is None or not api_visible(collection):
            raise AppError("not_found", 404, "Doküman bulunamadı")
        return document

    async def delete_document(self, identity: ApiKeyIdentity, document_id: UUID) -> None:
        """Silinenler'e (YT3 K12 c): portalda geri alınabilir, süre dolunca kalıcı silinir."""
        await self.get_document(identity, document_id)
        await self._documents.delete(api_principal(identity), document_id)

    async def search(self, identity: ApiKeyIdentity, collection_ids: list[UUID], query: str,
                     top_k: int) -> list[Hit]:
        ids = tuple(dict.fromkeys(collection_ids))
        async with self._scope(identity.tenant_id) as unit:
            for cid in ids:
                collection = await unit.collections.get(cid)
                if collection is None or not api_visible(collection):
                    raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
            per_minute = (await unit.effective_limits())[Limit.SEARCH_PER_MINUTE]
        if not await self._limiter.hit(SEARCH_BUCKET.key(identity.tenant_id), per_minute, SEARCH_BUCKET.window_s):
            raise AppError("rate_limited", 429, "Dakikalık arama sınırı doldu")
        return await self._search(identity.key).search(
            SearchQuery(identity.tenant_id, ids, clean_query(query), (), top_k, ALL_LISTS))

    async def _open(self, identity: ApiKeyIdentity, collection_id: UUID) -> Collection:
        async with self._scope(identity.tenant_id) as unit:
            collection = await unit.collections.get(collection_id)
        if collection is None or not api_visible(collection):
            raise AppError.shared(Shared.NOT_FOUND, _NOT_FOUND)
        return collection

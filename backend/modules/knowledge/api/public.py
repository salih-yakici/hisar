"""Genel RAG API'si (M2 adım 6, docs/03 › Genel RAG API'si): `Authorization: Bearer <müşterinin API anahtarı>`.
Traefik `api.*` altında yalnızca `/v1/collections`, `/v1/documents`, `/v1/search` bu sürece gelir. Anahtar platformun
`ApiKeys` sözleşmesiyle doğrulanır (agent-service ile aynı yol). Yükleme gövdesi elle okunur (boyut, portal gibi)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError, bind_tenant
from modules.knowledge.contract import Collection, Document
from modules.knowledge.domain.search import MAX_COLLECTIONS, QUERY_MAX_CHARS
from modules.knowledge.services.public_api import RagApi
from modules.platform.contract import ApiKeyIdentity

router = APIRouter(prefix="/v1")
MULTIPART_OVERHEAD = 64 * 1024


async def api_key(request: Request) -> ApiKeyIdentity:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or not header[7:].strip():
        raise AppError("not_authenticated", 401, "Authorization: Bearer <API anahtarı> gerekli")
    identity = await request.app.state.api_keys.authenticate(header[7:].strip())
    bind_tenant(request, identity.tenant_id)
    return identity


def rag_api(request: Request) -> RagApi:
    return request.app.state.rag_api


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)


class CollectionPublic(BaseModel):
    id: UUID
    name: str
    description: str | None
    document_count: int
    ready_count: int
    failed_count: int
    created_at: datetime
    updated_at: datetime


class DocumentPublic(BaseModel):
    id: UUID
    collection_id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    version: int
    status: str            # pending | processing | ready | failed
    error: str | None
    page_count: int | None
    chunk_count: int
    queue_position: int | None = None
    created_at: datetime
    updated_at: datetime


class UploadPublic(BaseModel):
    document: DocumentPublic
    replaced: bool
    unchanged: bool


class SearchPublicIn(BaseModel):
    collection_ids: list[UUID] = Field(min_length=1, max_length=MAX_COLLECTIONS)
    query: str = Field(min_length=1, max_length=QUERY_MAX_CHARS)
    top_k: int = Field(default=8, ge=1, le=20)


class ChunkPublic(BaseModel):
    content: str
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    score: float


class SearchPublicOut(BaseModel):
    chunks: list[ChunkPublic]


def _collection(c: Collection) -> CollectionPublic:
    return CollectionPublic(id=c.id, name=c.name, description=c.description, document_count=c.document_count,
                            ready_count=c.ready_count, failed_count=c.failed_count, created_at=c.created_at,
                            updated_at=c.updated_at)


def _document(d: Document, position: int | None = None) -> DocumentPublic:
    return DocumentPublic(id=d.id, collection_id=d.collection_id, filename=d.filename, mime_type=d.mime_type,
                          size_bytes=d.size_bytes, version=d.version, status=d.status.value, error=d.error,
                          page_count=d.page_count, chunk_count=d.chunk_count, queue_position=position,
                          created_at=d.created_at, updated_at=d.updated_at)


@router.get("/collections", response_model=list[CollectionPublic])
async def list_collections(identity: ApiKeyIdentity = Depends(api_key), api: RagApi = Depends(rag_api)):
    return [_collection(c) for c in await api.list_collections(identity)]


@router.post("/collections", response_model=CollectionPublic, status_code=201)
async def create_collection(body: CollectionIn, identity: ApiKeyIdentity = Depends(api_key),
                            api: RagApi = Depends(rag_api)):
    return _collection(await api.create_collection(identity, body.name, body.description))


@router.get("/documents", response_model=list[DocumentPublic])
async def list_documents(collection_id: UUID, identity: ApiKeyIdentity = Depends(api_key),
                         api: RagApi = Depends(rag_api)):
    return [_document(i.document, i.queue_position) for i in await api.list_documents(identity, collection_id)]


@router.post(
    "/documents", response_model=UploadPublic, status_code=202,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["collection_id", "file"],
        "properties": {"collection_id": {"type": "string", "format": "uuid"},
                       "file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def upload(request: Request, identity: ApiKeyIdentity = Depends(api_key), api: RagApi = Depends(rag_api),
                 idempotency_key: str | None = Header(default=None, min_length=8, max_length=200)):
    """Aynı ad + aynı içerik → `unchanged` (200); aynı ad yeni içerik → yeni sürüm (202). `Idempotency-Key` ile
    tekrar edilen istek ilk sonucu döner."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    ceiling = await request.app.state.upload_ceiling(identity.tenant_id)
    if int(length) > ceiling + MULTIPART_OVERHEAD:
        raise AppError("document_too_large", 413, f"Dosya en fazla {ceiling} bayt")
    form = await request.form(max_files=1, max_fields=2)
    try:
        file, raw_id = form.get("file"), form.get("collection_id")
        if not isinstance(file, UploadFile) or file.size is None or not isinstance(raw_id, str):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'collection_id' ve 'file' alanları gerekli")
        try:
            collection_id = UUID(raw_id)
        except ValueError:
            raise AppError("validation_error", 422, "collection_id geçersiz") from None
        result = await api.upload(identity, collection_id, file.filename, file.file, file.size, idempotency_key)
    finally:
        await form.close()
    body = UploadPublic(document=_document(result.document), replaced=result.replaced, unchanged=result.unchanged)
    return JSONResponse(body.model_dump(mode="json"), status_code=200 if result.unchanged else 202)


@router.get("/documents/{document_id}", response_model=DocumentPublic)
async def get_document(document_id: UUID, identity: ApiKeyIdentity = Depends(api_key),
                       api: RagApi = Depends(rag_api)):
    return _document(await api.get_document(identity, document_id))


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(document_id: UUID, identity: ApiKeyIdentity = Depends(api_key),
                          api: RagApi = Depends(rag_api)):
    await api.delete_document(identity, document_id)
    return Response(status_code=204)


@router.post("/search", response_model=SearchPublicOut)
async def search(body: SearchPublicIn, identity: ApiKeyIdentity = Depends(api_key), api: RagApi = Depends(rag_api)):
    hits = await api.search(identity, body.collection_ids, body.query, body.top_k)
    return SearchPublicOut(chunks=[ChunkPublic(content=h.content, document_id=h.document_id, filename=h.filename,
                                               heading_path=list(h.heading_path), page_from=h.page_from,
                                               page_to=h.page_to, score=round(h.score, 6)) for h in hits])


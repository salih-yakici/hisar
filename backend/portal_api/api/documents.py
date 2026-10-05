"""Doküman uçları. Yükleme gövdeyi elle okur: FastAPI File() parametresi gövdeyi bağımlılıklardan
ÖNCE ayrıştırırdı — boyut denetimi ancak tamamı diske yazıldıktan sonra yapılabilirdi."""
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from portal_api.api.schemas import DocumentContentOut, DocumentOut, DocumentSectionOut, DocumentUploadOut
from portal_api.api.security import current_principal
from portal_api.dependencies import get_documents_service, get_scope
from portal_api.ports import TenantScope
from portal_api.services.documents_service import DocumentsService, ListedDocument

router = APIRouter()
MULTIPART_OVERHEAD = 64 * 1024     # sınır + başlıklar


async def get_upload_ceiling(principal: Principal = Depends(current_principal),
                             scope: TenantScope = Depends(get_scope)) -> int:
    """Kiracının document_max_bytes değeri: gövde okunmadan önceki üst sınır."""
    async with scope(principal.tenant_id) as uow:
        return (await uow.effective_limits())[Limit.DOCUMENT_MAX_BYTES]


def document_out(item: ListedDocument) -> DocumentOut:
    d = item.document
    return DocumentOut(id=d.id, collection_id=d.collection_id, filename=d.filename, mime_type=d.mime_type,
                       size_bytes=d.size_bytes, version=d.version, status=d.status.value, error=d.error,
                       page_count=d.page_count, chunk_count=d.chunk_count, queue_position=item.queue_position,
                       created_at=d.created_at, updated_at=d.updated_at)


@router.get("/collections/{collection_id}/documents", response_model=list[DocumentOut])
async def list_documents(collection_id: UUID, principal: Principal = Depends(current_principal),
                         svc: DocumentsService = Depends(get_documents_service)):
    return [document_out(i) for i in await svc.list(principal, collection_id)]


@router.post(
    "/collections/{collection_id}/documents",
    response_model=DocumentUploadOut,
    status_code=202,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def upload(collection_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                 svc: DocumentsService = Depends(get_documents_service),
                 ceiling: int = Depends(get_upload_ceiling),
                 idempotency_key: str | None = Header(default=None, min_length=8, max_length=200)):
    # Gövde okunmadan: uzunluk bilinmeli ve kiracı sınırının üstünde olmamalı
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    if int(length) > ceiling + MULTIPART_OVERHEAD:
        raise AppError("document_too_large", 413, f"Dosya en fazla {ceiling} bayt")
    form = await request.form(max_files=1, max_fields=1)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile) or file.size is None:
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        result = await svc.upload(principal, collection_id, file.filename, file.file, file.size, idempotency_key)
    finally:
        await form.close()
    body = DocumentUploadOut(document=document_out(ListedDocument(result.document, None)),
                             replaced=result.replaced, unchanged=result.unchanged)
    return JSONResponse(body.model_dump(mode="json"), status_code=200 if result.unchanged else 202)


@router.get("/documents/{document_id}/content", response_model=DocumentContentOut)
async def content(document_id: UUID, principal: Principal = Depends(current_principal),
                  svc: DocumentsService = Depends(get_documents_service)):
    """İndekslenmiş metin, başlık ve sayfasıyla (aramanın ve asistanın gördüğü hâli)."""
    result = await svc.content(principal, document_id)
    return DocumentContentOut(
        document=document_out(ListedDocument(result.document, None)), truncated=result.truncated,
        sections=[DocumentSectionOut(heading_path=list(s.heading_path), page_from=s.page_from, page_to=s.page_to,
                                     content=s.content) for s in result.sections])


@router.delete("/documents/{document_id}", status_code=204)
async def delete(document_id: UUID, principal: Principal = Depends(current_principal),
                 svc: DocumentsService = Depends(get_documents_service)):
    await svc.delete(principal, document_id)
    return Response(status_code=204)

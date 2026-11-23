"""Doküman uçları. Yükleme gövdeyi elle okur: FastAPI File() parametresi gövdeyi bağımlılıklardan
ÖNCE ayrıştırırdı — boyut denetimi ancak tamamı diske yazıldıktan sonra yapılabilirdi."""
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse

from apps.portal_api.api.knowledge.schemas import (
    DocumentContentOut,
    DocumentOut,
    DocumentSectionOut,
    DocumentUploadOut,
    TrashOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.wiring.knowledge import get_documents_service
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.knowledge.contract import Documents, ListedDocument

router = APIRouter()


def document_out(item: ListedDocument) -> DocumentOut:
    d = item.document
    return DocumentOut(id=d.id, collection_id=d.collection_id, filename=d.filename, mime_type=d.mime_type,
                       size_bytes=d.size_bytes, version=d.version, status=d.status.value, error=d.error,
                       page_count=d.page_count, chunk_count=d.chunk_count, queue_position=item.queue_position,
                       created_at=d.created_at, updated_at=d.updated_at, deleted_at=d.deleted_at)


@router.get("/collections/{collection_id}/documents", response_model=list[DocumentOut])
async def list_documents(collection_id: UUID, principal: Principal = Depends(current_principal),
                         svc: Documents = Depends(get_documents_service)):
    return [document_out(i) for i in await svc.list(principal, collection_id)]


@router.post(
    "/collections/{collection_id}/documents",
    response_model=DocumentUploadOut,
    status_code=202,
    openapi_extra=UPLOAD_BODY,
)
async def upload(collection_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                 svc: Documents = Depends(get_documents_service),
                 idempotency_key: str | None = Header(default=None, min_length=8, max_length=200)):
    ceiling = await svc.upload_ceiling(principal)       # gövde okunmadan: kiracı sınırı
    too_large = AppError("document_too_large", 413, f"Dosya en fazla {ceiling} bayt")
    async with single_file(request, ceiling, too_large) as file:
        result = await svc.upload(principal, collection_id, file.filename, file.file, file.size, idempotency_key)
    body = DocumentUploadOut(document=document_out(ListedDocument(result.document, None)),
                             replaced=result.replaced, unchanged=result.unchanged)
    return JSONResponse(body.model_dump(mode="json"), status_code=200 if result.unchanged else 202)


@router.get("/documents/{document_id}/content", response_model=DocumentContentOut)
async def content(document_id: UUID, principal: Principal = Depends(current_principal),
                  svc: Documents = Depends(get_documents_service)):
    """İndekslenmiş metin, başlık ve sayfasıyla (aramanın ve asistanın gördüğü hâli)."""
    result = await svc.content(principal, document_id)
    return DocumentContentOut(
        document=document_out(ListedDocument(result.document, None)), truncated=result.truncated,
        sections=[DocumentSectionOut(heading_path=list(s.heading_path), page_from=s.page_from, page_to=s.page_to,
                                     content=s.content) for s in result.sections])


@router.delete("/documents/{document_id}", status_code=204)
async def delete(document_id: UUID, purge: bool = False, principal: Principal = Depends(current_principal),  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                 svc: Documents = Depends(get_documents_service)):
    """Silinenler'e taşı (düzenler, geri alınır). `purge=true`: hemen kalıcı imha (KVKK, collections.delete)."""
    await svc.delete(principal, document_id, purge)
    return Response(status_code=204)


@router.get("/collections/{collection_id}/trash", response_model=TrashOut)
async def trash(collection_id: UUID, principal: Principal = Depends(current_principal),
                svc: Documents = Depends(get_documents_service)):
    """Silinenler (görür): süre dolunca kalıcı silinir."""
    documents, days = await svc.trash(principal, collection_id)
    return TrashOut(retention_days=days, documents=[document_out(ListedDocument(d, None)) for d in documents])


@router.post("/documents/{document_id}/restore", response_model=DocumentOut)
async def restore(document_id: UUID, principal: Principal = Depends(current_principal),
                  svc: Documents = Depends(get_documents_service)):
    """Silinenler'den geri al (düzenler): parçalar yeniden aranır."""
    return document_out(ListedDocument(await svc.restore(principal, document_id), None))

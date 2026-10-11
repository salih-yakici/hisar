"""Genel asistan sohbeti (ADR-037) ve sohbete dosya ekleme (ADR-038). Genel asistan her zaman konuşma geçmişiyle
(sunucuda saklanır, yalnızca sahibi görür — ADR-032); kurum kapattıysa 403 `general_assistant_disabled`.
Ek yükleme gövdeyi elle okur (documents.py ile aynı neden: boyut, gövde okunmadan denetlensin)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from portal_api.api.chat_io import chat_out, sse_response
from portal_api.api.schemas import AttachmentOut, ChatOut, GeneralChatIn
from portal_api.api.security import current_principal
from portal_api.dependencies import get_attachment_service, get_conversation_service, get_scope
from portal_api.domain.conversation import GENERAL
from portal_api.ports import TenantScope
from portal_api.services.attachment_service import AttachmentService
from portal_api.services.conversation_service import ConversationService

router = APIRouter(prefix="/chat")
MULTIPART_OVERHEAD = 64 * 1024


@router.post("", response_model=ChatOut)
async def chat(body: GeneralChatIn, principal: Principal = Depends(current_principal),
               conversations: ConversationService = Depends(get_conversation_service)):
    return chat_out(await conversations.ask(principal, GENERAL, body.conversation_id, body.message,
                                            body.attachment_ids))


@router.post("/stream", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(body: GeneralChatIn, principal: Principal = Depends(current_principal),
                      conversations: ConversationService = Depends(get_conversation_service)):
    """Akışlı genel asistan (SSE)."""
    return await sse_response(await conversations.stream(principal, GENERAL, body.conversation_id, body.message,
                                                         body.attachment_ids))


async def get_attachment_ceiling(principal: Principal = Depends(current_principal),
                                 scope: TenantScope = Depends(get_scope)) -> int:
    async with scope(principal.tenant_id) as uow:
        return (await uow.effective_limits())[Limit.CHAT_ATTACHMENT_MAX_BYTES]


@router.post(
    "/attachments",
    response_model=AttachmentOut,
    status_code=201,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def upload_attachment(request: Request, raw: bool = False, principal: Principal = Depends(current_principal),
                            svc: AttachmentService = Depends(get_attachment_service),
                            ceiling: int = Depends(get_attachment_ceiling)):
    """Sohbete dosya ekle (ADR-038): metni çıkarılır. `raw=true` (hedef asistanda kod çalıştırma açık, ADR-042):
    ham dosya da kısa süre saklanır ve sandbox'a girdi olur; aksi halde dosyanın kendisi saklanmaz. Sohbet iletisinde
    `attachment_ids` ile gönderilince konuşmaya bağlanır; gönderilmezse bir gün içinde silinir."""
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
        attachment = await svc.upload(principal, file.filename, file.file, file.size, keep_raw=raw)
    finally:
        await form.close()
    return AttachmentOut(id=attachment.id, filename=attachment.filename, chars=attachment.chars,
                         truncated=attachment.truncated)


@router.delete("/attachments/{attachment_id}", status_code=204)
async def delete_attachment(attachment_id: UUID, principal: Principal = Depends(current_principal),
                            svc: AttachmentService = Depends(get_attachment_service)):
    """Gönderilmemiş eki kaldır."""
    await svc.delete(principal, attachment_id)
    return Response(status_code=204)

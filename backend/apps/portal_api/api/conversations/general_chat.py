"""Genel asistan sohbeti (ADR-037) ve sohbete dosya ekleme (ADR-038). Genel asistan her zaman konuşma geçmişiyle
(sunucuda saklanır, yalnızca sahibi görür — ADR-032); kurum kapattıysa 403 `general_assistant_disabled`.
Ek yükleme ortak işlevle (`uploads.single_file`: boyut gövde okunmadan denetlenir)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse

from apps.portal_api.api.conversations.chat_io import chat_out, sse_response
from apps.portal_api.api.conversations.schemas import AttachmentOut, ChatOut, GeneralChatIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.wiring.conversations import get_attachment_service, get_conversation_service
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.conversations.contract import GENERAL, Attachments, Conversations

router = APIRouter(prefix="/chat")


@router.post("", response_model=ChatOut)
async def chat(body: GeneralChatIn, principal: Principal = Depends(current_principal),
               conversations: Conversations = Depends(get_conversation_service)):
    """`project_id` (KPA): yeni sohbeti eriştiğin projede aç; proje talimatıyla cevaplanır."""
    return chat_out(await conversations.ask(principal, GENERAL, body.conversation_id, body.message,
                                            body.attachment_ids, **body.model_dump(include={"project_id"})))


@router.post("/stream", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(body: GeneralChatIn, principal: Principal = Depends(current_principal),
                      conversations: Conversations = Depends(get_conversation_service)):
    """Akışlı genel asistan (SSE)."""
    project = body.model_dump(include={"project_id"})
    return await sse_response(await conversations.stream(principal, GENERAL, body.conversation_id, body.message,
                                                         body.attachment_ids, **project))


@router.post(
    "/attachments",
    response_model=AttachmentOut,
    status_code=201,
    openapi_extra=UPLOAD_BODY,
)
async def upload_attachment(request: Request, *, raw: bool = False, principal: Principal = Depends(current_principal),
                            svc: Attachments = Depends(get_attachment_service)):
    """Sohbete dosya ekle (ADR-038): metni çıkarılır. `raw=true` (hedef asistanda kod çalıştırma açık, ADR-042):
    ham dosya da kısa süre saklanır ve sandbox'a girdi olur; aksi halde dosyanın kendisi saklanmaz. Sohbet iletisinde
    `attachment_ids` ile gönderilince konuşmaya bağlanır; gönderilmezse bir gün içinde silinir."""
    ceiling = await svc.ceiling(principal)
    too_large = AppError("document_too_large", 413, f"Dosya en fazla {ceiling} bayt")
    async with single_file(request, ceiling, too_large) as file:
        upload = svc.upload_for_sandbox if raw else svc.upload
        attachment = await upload(principal, file.filename, file.file, file.size)
    return AttachmentOut.model_validate(attachment)


@router.delete("/attachments/{attachment_id}", status_code=204)
async def delete_attachment(attachment_id: UUID, principal: Principal = Depends(current_principal),
                            svc: Attachments = Depends(get_attachment_service)):
    """Gönderilmemiş eki kaldır."""
    await svc.delete(principal, attachment_id)
    return Response(status_code=204)

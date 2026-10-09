"""Genel asistan sohbeti (ADR-037): Sohbet ekranının dokümansız yerleşik asistanı. Her zaman konuşma geçmişiyle
(sunucuda saklanır, yalnızca sahibi görür — ADR-032); kurum kapattıysa 403 `general_assistant_disabled`."""
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from hisar_core.identity import Principal
from portal_api.api.chat_io import chat_out, sse_response
from portal_api.api.schemas import ChatOut, GeneralChatIn
from portal_api.api.security import current_principal
from portal_api.dependencies import get_conversation_service
from portal_api.domain.conversation import GENERAL
from portal_api.services.conversation_service import ConversationService

router = APIRouter(prefix="/chat")


@router.post("", response_model=ChatOut)
async def chat(body: GeneralChatIn, principal: Principal = Depends(current_principal),
               conversations: ConversationService = Depends(get_conversation_service)):
    return chat_out(await conversations.ask(principal, GENERAL, body.conversation_id, body.message))


@router.post("/stream", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(body: GeneralChatIn, principal: Principal = Depends(current_principal),
                      conversations: ConversationService = Depends(get_conversation_service)):
    """Akışlı genel asistan (SSE)."""
    return await sse_response(await conversations.stream(principal, GENERAL, body.conversation_id, body.message))

from fastapi import APIRouter, Depends

from hisar_core.identity import Principal
from portal_api.api.assistants import chat_out
from portal_api.api.schemas import ChatOut, PlaygroundChatIn
from portal_api.api.security import current_principal
from portal_api.dependencies import get_chat_service
from portal_api.domain.chat import ChatMessage, ModelSettings
from portal_api.services.chat_service import ChatService

router = APIRouter(prefix="/playground")


@router.post("/chat", response_model=ChatOut)
async def chat(body: PlaygroundChatIn, principal: Principal = Depends(current_principal),
               svc: ChatService = Depends(get_chat_service)):
    """Düz model (docs/03 › Playground): asistan denemesi `POST /assistants/{id}/chat` ile."""
    result = await svc.ask_model(principal, ModelSettings(body.model, body.system_prompt, body.temperature),
                                 [ChatMessage(m.role, m.content) for m in body.messages])
    return chat_out(result)

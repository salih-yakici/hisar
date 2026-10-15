from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from apps.portal_api.api.conversations.chat_io import chat_out, sse_response
from apps.portal_api.api.conversations.schemas import ChatOut, ModelOut, PlaygroundChatIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import get_model_catalog
from apps.portal_api.wiring.conversations import get_chat_service
from hisar_core.identity import Principal
from modules.conversations.contract import Chat, ChatMessage, ModelSettings
from modules.inference.contract import ModelCatalog

router = APIRouter(prefix="/playground")


CUSTOMER_ROLES = ("strong", "medium", "embedding")


@router.get("/models", response_model=list[ModelOut])
async def models(_: Principal = Depends(current_principal), catalog: ModelCatalog = Depends(get_model_catalog)):
    """Kurumun API'de kullanacağı model adları (rol başına). Ad models.toml'dan; değişince burası da değişir."""
    return [ModelOut(role=r, name=catalog.name(r), kind=catalog.model(r).kind) for r in CUSTOMER_ROLES]


@router.post("/chat", response_model=ChatOut)
async def chat(body: PlaygroundChatIn, principal: Principal = Depends(current_principal),
               svc: Chat = Depends(get_chat_service)):
    """Düz model (docs/03 › Playground): asistan denemesi `POST /assistants/{id}/chat` ile."""
    result = await svc.ask_model(principal, ModelSettings(body.model, body.system_prompt, body.temperature),
                                 [ChatMessage(m.role, m.content) for m in body.messages])
    return chat_out(result)


@router.post("/chat/stream", response_class=StreamingResponse, responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(body: PlaygroundChatIn, principal: Principal = Depends(current_principal),
                      svc: Chat = Depends(get_chat_service)):
    """Akışlı düz model (SSE)."""
    return await sse_response(await svc.stream_model(
        principal, ModelSettings(body.model, body.system_prompt, body.temperature),
        [ChatMessage(m.role, m.content) for m in body.messages]))

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_chat_service
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import Completion, Stream
from agent_service.services.chat_service import ChatService

router = APIRouter()


@router.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    caller: CallerKey = Depends(get_caller),
    chat: ChatService = Depends(get_chat_service),
):
    match await chat.run(caller, await request.json()):
        case Stream(chunks):
            return StreamingResponse(chunks, media_type="text/event-stream")
        case Completion(body):
            return body

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_chat_service, get_run_service
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import Completion, Stream
from agent_service.services.chat_service import ChatService
from agent_service.services.run_service import RunService

router = APIRouter()


@router.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    caller: CallerKey = Depends(get_caller),
    chat: ChatService = Depends(get_chat_service),
    runs: RunService = Depends(get_run_service),
):
    body = await request.json()
    match await chat.run(caller, body):
        case Stream(chunks):
            return StreamingResponse(chunks, media_type="text/event-stream")
        case Completion(completion):
            # Onaya düştüyse (API anahtarı): devam edilebilir çalıştırma kaydı (ADR-046)
            return await runs.adopt(caller, body, completion)

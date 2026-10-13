"""Agent Protocol koşu uçları (HS adım 4c): portalın iç taşıması; istemcisi `langgraph_sdk`. Durumsuz koşu
(`/runs/wait`, `/runs/stream`), biçim LangGraph sunucusununki (domain/run_stream.py). Müşteri API'si değildir:
yalnızca portal sohbet ve gömme anahtarı; API anahtarı `/v1/chat/completions` ve `/v1/runs` kullanır (docs/03)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_chat_service
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import Completion, Stream
from agent_service.domain.run_stream import chat_body, values
from agent_service.services.chat_service import ChatService
from hisar_core.errors import AppError

router = APIRouter(prefix="/runs")


def _internal(caller: CallerKey) -> None:
    if not (caller.is_portal_chat or caller.is_embed):
        raise AppError("not_found", 404, "Bulunamadı")


@router.post("/wait")
async def wait(request: Request, caller: CallerKey = Depends(get_caller),
               chat: ChatService = Depends(get_chat_service)):
    _internal(caller)
    match await chat.run(caller, chat_body(await request.json(), stream=False), protocol="agent"):
        case Completion(completion):
            return JSONResponse(values(completion))
        case Stream():
            raise AppError("internal_error", 500, "Beklenmeyen akış")


@router.post("/stream")
async def stream(request: Request, caller: CallerKey = Depends(get_caller),
                 chat: ChatService = Depends(get_chat_service)):
    _internal(caller)
    match await chat.run(caller, chat_body(await request.json(), stream=True), protocol="agent"):
        case Stream(chunks):
            return StreamingResponse(chunks, media_type="text/event-stream",
                                     headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        case Completion():
            raise AppError("internal_error", 500, "Beklenmeyen tek parça yanıt")

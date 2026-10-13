"""Agent Protocol uçları (HS 4c, AP): istemcisi `langgraph_sdk`, biçim LangGraph sunucusununki.
- Durumsuz koşu `/runs/wait`, `/runs/stream` (domain/run_stream.py).
- Asistanlar `/assistants/search`, `/assistants/count`, `/assistants/{id}`, `/assistants/{id}/schemas`
  (services/assistant_directory.py).
Şimdilik müşteri API'si değildir: yalnızca portal sohbet ve gömme anahtarı (dışarı açma AP adım 4; docs/03)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_assistant_directory, get_chat_service
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import Completion, Stream
from agent_service.domain.run_stream import chat_body, values
from agent_service.services.assistant_directory import AssistantDirectory
from agent_service.services.chat_service import ChatService
from hisar_core.errors import AppError

router = APIRouter()


def _internal(caller: CallerKey) -> None:
    if not (caller.is_portal_chat or caller.is_embed):
        raise AppError("not_found", 404, "Bulunamadı")


@router.post("/runs/wait")
async def wait(request: Request, caller: CallerKey = Depends(get_caller),
               chat: ChatService = Depends(get_chat_service)):
    _internal(caller)
    match await chat.run(caller, chat_body(await request.json(), stream=False), protocol="agent"):
        case Completion(completion):
            return JSONResponse(values(completion))
        case Stream():
            raise AppError("internal_error", 500, "Beklenmeyen akış")


@router.post("/runs/stream")
async def stream(request: Request, caller: CallerKey = Depends(get_caller),
                 chat: ChatService = Depends(get_chat_service)):
    _internal(caller)
    match await chat.run(caller, chat_body(await request.json(), stream=True), protocol="agent"):
        case Stream(chunks):
            return StreamingResponse(chunks, media_type="text/event-stream",
                                     headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        case Completion():
            raise AppError("internal_error", 500, "Beklenmeyen tek parça yanıt")


@router.post("/assistants/search")
async def search_assistants(request: Request, caller: CallerKey = Depends(get_caller),
                            directory: AssistantDirectory = Depends(get_assistant_directory)):
    _internal(caller)
    return await directory.search(caller, await request.json())


@router.post("/assistants/count")
async def count_assistants(request: Request, caller: CallerKey = Depends(get_caller),
                           directory: AssistantDirectory = Depends(get_assistant_directory)):
    _internal(caller)
    return await directory.count(caller, await request.json())


@router.get("/assistants/{assistant_id}")
async def get_assistant(assistant_id: str, caller: CallerKey = Depends(get_caller),
                        directory: AssistantDirectory = Depends(get_assistant_directory)):
    _internal(caller)
    return await directory.get(caller, assistant_id)


@router.get("/assistants/{assistant_id}/schemas")
async def assistant_schemas(assistant_id: str, caller: CallerKey = Depends(get_caller),
                            directory: AssistantDirectory = Depends(get_assistant_directory)):
    _internal(caller)
    return await directory.schemas(caller, assistant_id)

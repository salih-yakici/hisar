"""Agent Protocol uçları (HS 4c, AP): istemcisi `langgraph_sdk`, biçim LangGraph sunucusununki.
- Durumsuz koşu `/runs/wait`, `/runs/stream` (domain/run_stream.py).
- Asistanlar `/assistants/search`, `/assistants/count`, `/assistants/{id}`, `/assistants/{id}/schemas`
  (services/assistant_directory.py).
- Thread'ler `/threads`, `/threads/search`, `/threads/count`, `/threads/{id}` (oku / metadata / sil),
  `/threads/{id}/state`, `/threads/{id}/history` (services/thread_service.py): yalnızca API anahtarının kendi
  thread'leri; durum checkpointer'dan (H20 adım 8a).
- Thread'de koşu `/threads/{id}/runs` (arka plan), `/runs/wait`, `/runs/stream`, koşu listesi, oku, iptal, bekle
  (`join`), sil (services/thread_runs.py; H20 adım 8a); akışa yeniden bağlanma (8b, K7a).
Durumsuz koşu ve asistanlar portalın iç taşıması (yalnızca portal sohbet ve gömme anahtarı). Thread ve thread koşusu
uçları müşteri API'si: Traefik `https://<API_HOST>/agent/threads…` (H20 adım 8e, K9; docs/03)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import (
    get_assistant_directory,
    get_chat_service,
    get_thread_run_service,
    get_thread_service,
)
from apps.agent_service.domain.caller import CallerKey
from apps.agent_service.domain.chat import Completion, Stream
from apps.agent_service.domain.run_stream import chat_body, values
from apps.agent_service.services.assistant_directory import AssistantDirectory
from apps.agent_service.services.chat_service import ChatService
from apps.agent_service.services.thread_runs import ThreadRunService
from apps.agent_service.services.thread_service import ThreadService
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


async def _json(request: Request) -> object:
    return await request.json() if await request.body() else None


@router.post("/threads")
async def create_thread(request: Request, caller: CallerKey = Depends(get_caller),
                        threads: ThreadService = Depends(get_thread_service)):
    return await threads.create(caller, await _json(request))


@router.post("/threads/search")
async def search_threads(request: Request, caller: CallerKey = Depends(get_caller),
                         threads: ThreadService = Depends(get_thread_service)):
    return await threads.search(caller, await _json(request))


@router.post("/threads/count")
async def count_threads(request: Request, caller: CallerKey = Depends(get_caller),
                        threads: ThreadService = Depends(get_thread_service)):
    return await threads.count(caller, await _json(request))


@router.get("/threads/{thread_id}")
async def get_thread(thread_id: str, caller: CallerKey = Depends(get_caller),
                     threads: ThreadService = Depends(get_thread_service)):
    return await threads.get(caller, thread_id)


@router.patch("/threads/{thread_id}")
async def update_thread(thread_id: str, request: Request, caller: CallerKey = Depends(get_caller),
                        threads: ThreadService = Depends(get_thread_service)):
    return await threads.update(caller, thread_id, await _json(request))


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: str, caller: CallerKey = Depends(get_caller),
                        threads: ThreadService = Depends(get_thread_service)):
    await threads.delete(caller, thread_id)
    return Response(status_code=204)


@router.get("/threads/{thread_id}/state")
async def thread_state(thread_id: str, caller: CallerKey = Depends(get_caller),
                       threads: ThreadService = Depends(get_thread_service)):
    return await threads.state(caller, thread_id)


@router.post("/threads/{thread_id}/history")
async def thread_history(thread_id: str, request: Request, caller: CallerKey = Depends(get_caller),
                         threads: ThreadService = Depends(get_thread_service)):
    return await threads.history(caller, thread_id, await _json(request))


# --- Thread'de koşu (H20 adım 8a) ------------------------------------------------------------------------------
_SSE = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


@router.post("/threads/{thread_id}/runs")
async def create_run(thread_id: str, request: Request, caller: CallerKey = Depends(get_caller),
                     runs: ThreadRunService = Depends(get_thread_run_service)):
    """Arka plan koşusu (DBOS, thread'de sırayla); koşu nesnesi hemen döner."""
    return await runs.background(caller, thread_id, await _json(request))


@router.post("/threads/{thread_id}/runs/wait")
async def wait_run(thread_id: str, request: Request, caller: CallerKey = Depends(get_caller),
                   runs: ThreadRunService = Depends(get_thread_run_service)):
    return await runs.wait(caller, thread_id, await _json(request))


@router.post("/threads/{thread_id}/runs/stream")
async def stream_run(thread_id: str, request: Request, caller: CallerKey = Depends(get_caller),
                     runs: ThreadRunService = Depends(get_thread_run_service)):
    return StreamingResponse(await runs.stream(caller, thread_id, await _json(request)),
                             media_type="text/event-stream", headers=_SSE)


@router.get("/threads/{thread_id}/runs")
async def list_runs(thread_id: str, limit: int = Query(10), offset: int = Query(0), status: str | None = None,
                    caller: CallerKey = Depends(get_caller),
                    runs: ThreadRunService = Depends(get_thread_run_service)):
    return await runs.list(caller, thread_id, limit, offset, status)


@router.get("/threads/{thread_id}/runs/{run_id}")
async def get_run(thread_id: str, run_id: UUID, caller: CallerKey = Depends(get_caller),
                  runs: ThreadRunService = Depends(get_thread_run_service)):
    return await runs.get(caller, thread_id, run_id)


@router.post("/threads/{thread_id}/runs/{run_id}/cancel")
async def cancel_run(thread_id: str, run_id: UUID, caller: CallerKey = Depends(get_caller),
                     runs: ThreadRunService = Depends(get_thread_run_service)):
    return await runs.cancel(caller, thread_id, run_id)


@router.get("/threads/{thread_id}/runs/{run_id}/join")
async def join_run(thread_id: str, run_id: UUID, caller: CallerKey = Depends(get_caller),
                   runs: ThreadRunService = Depends(get_thread_run_service)):
    return await runs.join(caller, thread_id, run_id)


@router.get("/threads/{thread_id}/runs/{run_id}/stream")
async def reconnect_run(thread_id: str, run_id: UUID, caller: CallerKey = Depends(get_caller),
                        runs: ThreadRunService = Depends(get_thread_run_service)):
    """Koşunun akışına yeniden bağlanma (K7a): adımlar, son durum, `end`; metin parçası yok."""
    return StreamingResponse(await runs.reconnect(caller, thread_id, run_id), media_type="text/event-stream",
                             headers=_SSE)


@router.delete("/threads/{thread_id}/runs/{run_id}", status_code=204)
async def delete_run(thread_id: str, run_id: UUID, caller: CallerKey = Depends(get_caller),
                     runs: ThreadRunService = Depends(get_thread_run_service)):
    await runs.delete(caller, thread_id, run_id)
    return Response(status_code=204)

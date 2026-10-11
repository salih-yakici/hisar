"""Çalıştırma API'si (ADR-046, docs/03 › Çalıştırmalar): müşterinin API anahtarıyla."""
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from agent_service.api.auth import get_caller
from agent_service.dependencies import get_run_service
from agent_service.domain.caller import CallerKey
from agent_service.services.run_service import Accepted, Done, Events, RunService

router = APIRouter(prefix="/v1/runs")

# Tarayıcıda çalıştırılabilir türler (html, svg, js) kendi türüyle dönmez — portal indirmesiyle aynı kural
_SAFE = frozenset({"application/pdf", "text/csv", "text/plain", "application/json", "image/png", "image/jpeg",
                   "application/zip", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                   "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                   "application/vnd.openxmlformats-officedocument.presentationml.presentation"})


def _respond(result: Accepted | Done | Events):
    match result:
        case Events(chunks):
            return StreamingResponse(chunks, media_type="text/event-stream",
                                     headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        case Accepted(run):
            return JSONResponse(run, status_code=202)
        case Done(run):
            return run


@router.post("")
async def create(request: Request, caller: CallerKey = Depends(get_caller),
                 runs: RunService = Depends(get_run_service)):
    """Asistanı çalıştır: bitene ya da onay gerekene kadar bekler; `stream: true` olaylar, `background: true` 202."""
    return _respond(await runs.start(caller, await request.json()))


@router.get("/{run_id}")
async def get(run_id: UUID, caller: CallerKey = Depends(get_caller), runs: RunService = Depends(get_run_service)):
    return await runs.get(caller, run_id)


@router.post("/{run_id}/actions/{action_id}")
async def act(run_id: UUID, action_id: UUID, request: Request, caller: CallerKey = Depends(get_caller),
              runs: RunService = Depends(get_run_service)):
    """Bekleyen yazma işlemine karar: `{decision: approve | reject}`; çalıştırma kaldığı yerden sürer."""
    return _respond(await runs.act(caller, run_id, action_id, await request.json()))


@router.post("/{run_id}/cancel")
async def cancel(run_id: UUID, caller: CallerKey = Depends(get_caller), runs: RunService = Depends(get_run_service)):
    return await runs.cancel(caller, run_id)


@router.get("/{run_id}/files/{file_id}")
async def file(run_id: UUID, file_id: UUID, caller: CallerKey = Depends(get_caller),
               runs: RunService = Depends(get_run_service)):
    name, content_type, data = await runs.download(caller, run_id, file_id)
    ascii_name = name.encode("ascii", "replace").decode().replace('"', "_")
    return Response(content=data, media_type=content_type if content_type in _SAFE else "application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename=\"{ascii_name}\"; "
                                                    f"filename*=UTF-8''{quote(name)}",
                             "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})

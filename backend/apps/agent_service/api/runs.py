"""Çalıştırma API'si (ADR-046, docs/03 › Çalıştırmalar): müşterinin API anahtarıyla. Gövde ve yanıt şemaları
`schemas.py` (H20 adım 7c); `Idempotency-Key` koşu açmada."""
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse, StreamingResponse

from apps.agent_service.api.auth import get_caller
from apps.agent_service.api.schemas import RunAction, RunCreate, RunOut
from apps.agent_service.dependencies import get_run_service
from hisar_core.http import IdempotencyKey
from modules.harness.domain.caller import CallerKey
from modules.harness.services.run_service import Accepted, Done, Events, RunService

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


_QUEUED: dict[int | str, dict[str, Any]] = {
    202: {"model": RunOut, "description": "Arka planda kuyrukta (`background: true`)"}}
# `stream: true`: OpenAI Responses adlarıyla SSE olayları (docs/03 › Çalıştırmalar)
_STREAM: dict[int | str, dict[str, Any]] = {200: {"content": {"text/event-stream": {}}}}


@router.post("", response_model=RunOut, responses=_QUEUED | _STREAM)
async def create(body: RunCreate, caller: CallerKey = Depends(get_caller), runs: RunService = Depends(get_run_service),
                 idempotency_key: IdempotencyKey = None):
    """Asistanı çalıştır: bitene ya da onay gerekene kadar bekler; `stream: true` olaylar, `background: true` 202.
    `Idempotency-Key`: aynı anahtar ve gövdeyle tekrar gelen istek yeni koşu açmaz, koşunun güncel hâlini döner."""
    return _respond(await runs.start(caller, body.body(), idempotency_key))


@router.get("/{run_id}", response_model=RunOut)
async def get(run_id: UUID, caller: CallerKey = Depends(get_caller), runs: RunService = Depends(get_run_service)):
    return await runs.get(caller, run_id)


@router.post("/{run_id}/actions/{action_id}", response_model=RunOut, responses=_QUEUED | _STREAM)
async def act(run_id: UUID, action_id: UUID, body: RunAction, caller: CallerKey = Depends(get_caller),
              runs: RunService = Depends(get_run_service)):
    """Bekleyen yazma işlemine karar: `{decision: approve | reject}`; çalıştırma kaldığı yerden sürer."""
    return _respond(await runs.act(caller, run_id, action_id, body.model_dump()))


@router.post("/{run_id}/cancel", response_model=RunOut)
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

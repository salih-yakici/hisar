"""Genel API'de toplu transkripsiyon (SES S5, docs/03 › Toplu transkripsiyon): `Authorization: Bearer <API anahtarı>`.
Taslak → dosya ekle (her biri çok parçalı `file`) → başlat → durum / sonuçlar. Anahtar yalnızca kendi açtığı işleri
görür (portalda açılan işler portalda). Başlatınca işin çağrıları bu anahtarla yapılır (şifreli saklanır)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from hisar_core.errors import AppError
from modules.platform.contract import ApiKeyIdentity
from modules.voice.api.batch_schemas import (
    BatchDetailOut,
    BatchIn,
    BatchItemOut,
    BatchOut,
    batch_out,
    detail_out,
    item_out,
)
from modules.voice.api.public import api_key, read_upload
from modules.voice.contract import Batch, BatchChannel, Batches
from modules.voice.domain.batches import results_csv
from modules.voice.domain.watermark import actor

router = APIRouter(prefix="/v1/audio/batches")
_UPLOAD = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}}}}}


def batches(request: Request) -> Batches:
    service = getattr(request.app.state, "batches", None)
    if service is None:
        raise AppError("queue_disabled", 503, "Toplu iş bu kurulumda kapalı")
    return service


async def _own(service: Batches, identity: ApiKeyIdentity, batch_id: UUID) -> tuple[Batch, list]:
    """Yalnızca bu anahtarın API'den açtığı iş (başkasınınki not_found — varlığı sızmaz)."""
    batch, items = await service.get(identity.tenant_id, batch_id)
    if batch.channel != BatchChannel.API or batch.created_by != actor(identity):
        raise AppError("not_found", 404, "Toplu iş bulunamadı")
    return batch, items


@router.post("", response_model=BatchOut, status_code=201)
async def create(body: BatchIn, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    return batch_out(await service.create(identity.tenant_id, body.draft(), "api", actor(identity)))


@router.get("", response_model=list[BatchOut])
async def list_batches(identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    listed = await service.list(identity.tenant_id, actor(identity))
    return [batch_out(b) for b in listed if b.channel == BatchChannel.API]


@router.get("/{batch_id}", response_model=BatchDetailOut)
async def get(batch_id: UUID, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    return detail_out(*await _own(service, identity, batch_id))


@router.post("/{batch_id}/files", response_model=BatchItemOut, status_code=201, openapi_extra=_UPLOAD)
async def add_file(batch_id: UUID, request: Request, identity: ApiKeyIdentity = Depends(api_key),
                   service: Batches = Depends(batches)):
    """Dosya sınırı kurum kısıtı `stt_file_max_bytes`; işte en çok `voice_batch_files_max` kayıt."""
    await _own(service, identity, batch_id)
    filename, content_type, audio = await read_upload(request, await request.app.state.stt_ceiling(
        identity.tenant_id), with_meta=True)
    return item_out(await service.add_file(identity.tenant_id, batch_id, filename, content_type, audio))


@router.post("/{batch_id}/start", response_model=BatchOut)
async def start(batch_id: UUID, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    await _own(service, identity, batch_id)
    return batch_out(await service.start(identity.tenant_id, batch_id, identity.key))


@router.get("/{batch_id}/items/{item_id}/transcript")
async def transcript(batch_id: UUID, item_id: UUID, identity: ApiKeyIdentity = Depends(api_key),
                     service: Batches = Depends(batches)) -> dict:
    """Kaydın transkripti (verbose_json: text, segments, duration)."""
    await _own(service, identity, batch_id)
    return await service.transcript(identity.tenant_id, batch_id, item_id)


@router.get("/{batch_id}/results.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
async def results(batch_id: UUID, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    batch, items = await _own(service, identity, batch_id)
    return Response(results_csv(batch.questions, items), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="toplu-{batch.id}.csv"'})


@router.post("/{batch_id}/cancel", response_model=BatchOut)
async def cancel(batch_id: UUID, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    await _own(service, identity, batch_id)
    return batch_out(await service.cancel(identity.tenant_id, batch_id, actor(identity)))


@router.delete("/{batch_id}", status_code=204)
async def delete(batch_id: UUID, identity: ApiKeyIdentity = Depends(api_key), service: Batches = Depends(batches)):
    await _own(service, identity, batch_id)
    await service.delete(identity.tenant_id, batch_id, actor(identity))
    return Response(status_code=204)

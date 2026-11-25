"""Ses › Toplu (SES S5): toplu transkripsiyon ve analiz. Kurallar voice modülünde (`Batches`); burada portal biçimi,
yetki ve kişi adı. Okuma ve oluşturma kurum üyesi; kayıt ekleme, başlatma, iptal ve silme işi açan ya da owner/admin.
Başlatınca iş kişi adına basılan 24 saatlik anahtarla yürür (harcama kuruma, kişiyle)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.voice.detect import people
from apps.portal_api.api.voice.schemas import BatchTranscriptOut
from apps.portal_api.dependencies import get_call_keys, get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from apps.portal_api.wiring.voice import batch_key, get_batches, get_voice_limits
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import CallKeys, TenantLimits
from modules.voice.api.batch_schemas import (
    BatchDetailOut,
    BatchIn,
    BatchItemOut,
    BatchOut,
    batch_out,
    detail_out,
    item_out,
)
from modules.voice.api.public import FILE_UPLOAD_OPENAPI, read_upload_file
from modules.voice.contract import Batch, BatchChannel, Batches, BatchStatus
from modules.voice.domain.batches import results_csv

router = APIRouter(prefix="/voice/batches")


class PortalBatchOut(BatchOut):
    mine: bool                  # işi bu kişi açtı (kayıt ekler, başlatır, iptal eder)


class PortalBatchDetailOut(BatchDetailOut):
    mine: bool


def _named[O: BatchOut](out: O, batch: Batch, principal: Principal, names: dict[str, str]) -> O:
    portal = batch.channel == BatchChannel.PORTAL
    out.created_by = names.get(batch.created_by, batch.created_by) if portal else batch.created_by
    return out


async def _manage(service: Batches, principal: Principal, batch_id: UUID) -> Batch:
    """İşi açan ya da owner/admin; başka kurumun işi not_found."""
    batch, _ = await service.get(principal.tenant_id, batch_id)
    if batch.created_by != principal.subject and not principal.can(Perm.VOICE_BATCHES_VIEW_ALL):
        raise AppError("forbidden", 403, "Bu işi yalnızca açan kişi ya da yönetici değiştirebilir")
    return batch


@router.get("", response_model=list[PortalBatchOut])
async def list_batches(principal: Principal = Depends(current_principal), service: Batches = Depends(get_batches),
                       scope: PgTenantScope = Depends(get_scope)):
    rows = await service.list(principal.tenant_id)
    names = await people(scope, principal) if rows else {}
    return [_named(PortalBatchOut(**batch_out(b).model_dump(), mine=b.created_by == principal.subject), b, principal,
                   names) for b in rows]


@router.post("", response_model=PortalBatchOut, status_code=201)
async def create(body: BatchIn, principal: Principal = Depends(current_principal),
                 service: Batches = Depends(get_batches)):
    b = await service.create(principal.tenant_id, body.draft(), "portal", principal.subject)
    return PortalBatchOut(**batch_out(b).model_dump(), mine=True)


@router.get("/{batch_id}", response_model=PortalBatchDetailOut)
async def get(batch_id: UUID, principal: Principal = Depends(current_principal),
              service: Batches = Depends(get_batches), scope: PgTenantScope = Depends(get_scope)):
    b, items = await service.get(principal.tenant_id, batch_id)
    out = PortalBatchDetailOut(**detail_out(b, items).model_dump(), mine=b.created_by == principal.subject)
    return _named(out, b, principal, await people(scope, principal))


@router.post("/{batch_id}/files", response_model=BatchItemOut, status_code=201, openapi_extra=FILE_UPLOAD_OPENAPI)
async def add_file(batch_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                   service: Batches = Depends(get_batches), limits: TenantLimits = Depends(get_voice_limits)):
    """Dosya sınırı kurum kısıtı `stt_file_max_bytes` (gövde okunmadan Content-Length ile)."""
    await _manage(service, principal, batch_id)
    ceiling = await limits.get(principal.tenant_id, Limit.STT_FILE_MAX_BYTES)
    filename, content_type, audio = await read_upload_file(request, ceiling)
    return item_out(await service.add_file(principal.tenant_id, batch_id, filename, content_type, audio))


@router.post("/{batch_id}/start", response_model=PortalBatchOut)
async def start(batch_id: UUID, principal: Principal = Depends(current_principal),
                service: Batches = Depends(get_batches), scope: PgTenantScope = Depends(get_scope),
                keys: CallKeys = Depends(get_call_keys)):
    batch = await _manage(service, principal, batch_id)
    if batch.status != BatchStatus.DRAFT or batch.files == 0:
        raise AppError("invalid_batch_state", 409, "Toplu iş kayıt eklenmiş taslak olmalı")
    b = await service.start(principal.tenant_id, batch_id, await batch_key(principal, scope, keys), principal.subject)
    return PortalBatchOut(**batch_out(b).model_dump(), mine=b.created_by == principal.subject)


@router.get("/{batch_id}/items/{item_id}/transcript", response_model=BatchTranscriptOut)
async def transcript(batch_id: UUID, item_id: UUID, principal: Principal = Depends(current_principal),
                     service: Batches = Depends(get_batches)):
    """Saklı nesnede olmayan `duration` / `segments` `null`; ek alanlar portalda düşer."""
    return BatchTranscriptOut.model_validate(await service.transcript(principal.tenant_id, batch_id, item_id))


@router.get("/{batch_id}/results.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
async def results(batch_id: UUID, principal: Principal = Depends(current_principal),
                  service: Batches = Depends(get_batches)):
    batch, items = await service.get(principal.tenant_id, batch_id)
    return Response(results_csv(batch.questions, items), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="toplu-{batch.id}.csv"'})


@router.post("/{batch_id}/cancel", response_model=PortalBatchOut)
async def cancel(batch_id: UUID, principal: Principal = Depends(current_principal),
                 service: Batches = Depends(get_batches)):
    await _manage(service, principal, batch_id)
    b = await service.cancel(principal.tenant_id, batch_id, principal.subject)
    return PortalBatchOut(**batch_out(b).model_dump(), mine=b.created_by == principal.subject)


@router.delete("/{batch_id}", status_code=204)
async def delete(batch_id: UUID, principal: Principal = Depends(current_principal),
                 service: Batches = Depends(get_batches)):
    await _manage(service, principal, batch_id)
    await service.delete(principal.tenant_id, batch_id, principal.subject)
    return Response(status_code=204)

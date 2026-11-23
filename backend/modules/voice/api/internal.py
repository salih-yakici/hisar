"""voice-service iç uçları (SES S6): Traefik'ten açılmaz (ses yüzü yalnızca /v1/audio/*); iç ağda voice-agent çağırır.
Kimlik görüşmenin anahtarıyla (kişinin portal anahtarı): kurum ve kişi anahtardan, gövdeden değil."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from hisar_core.errors import AppError
from modules.platform.contract import ApiKeyIdentity
from modules.voice.api.public import api_key
from modules.voice.domain.watermark import actor

router = APIRouter(prefix="/internal/voice")


@router.post("/calls", status_code=204, include_in_schema=False)
async def record_call(request: Request, identity: ApiKeyIdentity = Depends(api_key)):
    """Görüşme bitince üst veri (süre, tur, gecikmeler, bitiş nedeni), konuşma ölçüleri ve turlar (denetim izi)."""
    calls = getattr(request.app.state, "calls", None)
    if calls is None:
        raise AppError("call_records_disabled", 503, "Görüşme kaydı bu kurulumda kapalı")
    body = await request.json()
    if not isinstance(body, dict):
        raise AppError("validation_error", 422, "Görüşme özeti geçersiz")
    await calls.record(identity.tenant_id, actor(identity), body, identity.key)     # anahtar analiz için (şifreli)
    return Response(status_code=204)

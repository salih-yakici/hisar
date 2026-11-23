"""Ses › Doğrulama (SES S4b): "Bu ses bizde mi üretildi?" — yüklenen sesteki Hisar filigranı okunur. Kurallar genel
ses API'siyle aynı servisten (`Speech.detect`); burada yalnızca portal biçimi ve kişi adları. Yetki: kurum üyesi."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from starlette.datastructures import UploadFile

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from apps.portal_api.wiring.voice import get_speech, get_voice_caller
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import Speech, Synthesis, SynthesisChannel

router = APIRouter(prefix="/voice")


class SynthesisOut(BaseModel):
    id: str
    voice: str
    voice_name: str
    channel: str                # api · studio · preview
    actor: str                  # API anahtarının adı ya da kişinin e-postası (bulunamazsa kimliği)
    chars: int
    duration_ms: int
    created_at: datetime


class DetectionOut(BaseModel):
    watermarked: bool
    probability: float
    origin: str                 # tenant · other · unknown · none
    duration_ms: int
    matches: list[SynthesisOut]


async def tenant_timezone(scope: PgTenantScope, principal: Principal) -> str:
    """Kurumun saat dilimi (platform sözleşmesi, DZ3 A5): görüşme günleri ve haftaları bu dilimle."""
    async with scope(principal.tenant_id) as uow:
        return await uow.tenants.timezone()


async def people(scope: PgTenantScope, principal: Principal) -> dict[str, str]:
    """Portal kullanıcısının kimliği → e-posta (kayıtta yalnızca kimlik var)."""
    async with scope(principal.tenant_id) as uow:
        return {u.subject: u.email for u in await uow.users.list()}


def synthesis_out(s: Synthesis, names: dict[str, str]) -> SynthesisOut:
    actor = names.get(s.actor, s.actor) if s.channel != SynthesisChannel.API else s.actor
    return SynthesisOut(id=str(s.id), voice=s.voice, voice_name=s.voice_name, channel=s.channel, actor=actor,
                        chars=s.chars, duration_ms=s.duration_ms, created_at=s.created_at)


@router.post(
    "/detect", response_model=DetectionOut,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def detect(request: Request, principal: Principal = Depends(current_principal),
                 caller: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech),
                 scope: PgTenantScope = Depends(get_scope)):
    """Dosya sınırı kurum kısıtı (stt_file_max_bytes); WAV, FLAC, MP3, OGG."""
    form = await request.form(max_files=1, max_fields=2)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        result = await service.detect(caller, await file.read())
    finally:
        await form.close()
    names = await people(scope, principal) if result.matches else {}
    return DetectionOut(watermarked=result.watermarked, probability=result.probability, origin=result.origin,
                        duration_ms=result.duration_ms, matches=[synthesis_out(m, names) for m in result.matches])

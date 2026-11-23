"""Ses sahibinin rıza sayfası (SES S4a, ADR-088 eki): GİRİŞSİZ. Kimlik bağlantının sırrıdır; sır yolda ya da sorguda
değil `X-Voice-Consent` başlığında gelir (erişim loglarına düşmesin; portal sayfası onu adres çubuğunun # kısmından
okur). Kurallar voice modülünde (`Consent`): tek kullanımlık, süreli, deneme sınırlı; geçersiz bağlantı hep aynı
yanıt. Kayıt tarayıcıda 16 kHz tek kanal WAV'a çevrilir."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel
from starlette.datastructures import UploadFile

from apps.portal_api.wiring.voice import get_consent
from hisar_core.errors import AppError
from modules.voice.contract import Consent, ConsentStatus

router = APIRouter(prefix="/voice/consent")
MAX_UPLOAD_BYTES = 4 * 1024 * 1024        # 60 sn 16 kHz tek kanal WAV ≈ 1,9 MB
_UPLOAD = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}}}}}


class ConsentViewOut(BaseModel):
    tenant_name: str
    voice_name: str
    owner_name: str
    consent_text: str
    consent_version: str
    phrase: str
    status: ConsentStatus       # pending · verified
    expires_at: datetime
    sample_min_seconds: int
    sample_max_seconds: int
    attempts_left: int


class PhraseCheckOut(BaseModel):
    passed: bool
    score: float
    heard: str
    attempts_left: int


def _token(x_voice_consent: str = Header(default="", max_length=200)) -> str:
    if not x_voice_consent:
        raise AppError("consent_link_invalid", 404, "Bağlantı geçersiz ya da süresi dolmuş")
    return x_voice_consent


async def _audio(request: Request) -> bytes:
    form = await request.form(max_files=1, max_fields=1)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        data = await file.read(MAX_UPLOAD_BYTES + 1)
    finally:
        await form.close()
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError("voice_sample_invalid", 422, "Kayıt çok büyük; süreye dikkat ederek yeniden kaydet")
    return data


@router.get("", response_model=ConsentViewOut)
async def view(token: str = Depends(_token), consent: Consent = Depends(get_consent)):
    v = await consent.view(token)
    return ConsentViewOut(tenant_name=v.tenant_name, voice_name=v.voice_name, owner_name=v.owner_name,
                          consent_text=v.consent_text, consent_version=v.consent_version, phrase=v.phrase,
                          status=v.status, expires_at=v.expires_at, sample_min_seconds=v.sample_min_seconds,
                          sample_max_seconds=v.sample_max_seconds, attempts_left=v.attempts_left)


@router.post("/phrase", response_model=PhraseCheckOut, openapi_extra=_UPLOAD)
async def phrase(request: Request, token: str = Depends(_token), consent: Consent = Depends(get_consent)):
    check = await consent.verify(token, await _audio(request))
    return PhraseCheckOut(passed=check.passed, score=check.score, heard=check.heard, attempts_left=check.attempts_left)


@router.post("/sample", status_code=204, openapi_extra=_UPLOAD)
async def sample(request: Request, token: str = Depends(_token), consent: Consent = Depends(get_consent)):
    await consent.complete(token, await _audio(request))
    return Response(status_code=204)


@router.post("/decline", status_code=204)
async def decline(token: str = Depends(_token), consent: Consent = Depends(get_consent)):
    await consent.decline(token)
    return Response(status_code=204)

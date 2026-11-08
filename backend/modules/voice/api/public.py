"""Genel ses API'si (ADR-088, docs/03 › Ses API'si): OpenAI uyumlu, `Authorization: Bearer <müşterinin API anahtarı>`.
Traefik `api.*` altında yalnızca `/v1/audio/*` bu sürece gelir. Anahtar platformun `ApiKeys` sözleşmesiyle doğrulanır
(rag-service ile aynı yol). `model` alanı kabul edilir ama yok sayılır: model rolden gelir (OpenAI istemcileri
`whisper-1` / `tts-1` gönderir); kullanılan model `X-Hisar-Model` başlığında."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError, bind_tenant
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import DEFAULT_VOICE, Speech, SpeechRequest, TranscriptionRequest

router = APIRouter(prefix="/v1/audio")
MULTIPART_OVERHEAD = 64 * 1024
FORM_FIELDS = ("model", "language", "prompt", "response_format", "temperature", "timestamp_granularities[]")


async def api_key(request: Request) -> ApiKeyIdentity:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or not header[7:].strip():
        raise AppError("not_authenticated", 401, "Authorization: Bearer <API anahtarı> gerekli")
    identity = await request.app.state.api_keys.authenticate(header[7:].strip())
    bind_tenant(request, identity.tenant_id)
    return identity


def speech(request: Request) -> Speech:
    return request.app.state.speech


class SpeechIn(BaseModel):
    model: str | None = Field(default=None, max_length=100)          # yok sayılır (rol)
    input: str = Field(min_length=1, max_length=100_000)             # asıl sınır kurum kısıtı (tts_input_chars)
    voice: str = Field(default=DEFAULT_VOICE, max_length=40)
    response_format: str = "wav"
    speed: float = 1.0
    normalize: bool = True                                           # Türkçe okunuş (rakam, tutar, tarih, kısaltma)


class NormalizeIn(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)


class ChangePublic(BaseModel):
    start: int
    end: int
    original: str
    spoken: str
    source: str                                                      # rule (Türkçe okunuş) · lexicon (kurum sözlüğü)


class NormalizeOut(BaseModel):
    input: str
    spoken: str
    changes: list[ChangePublic]


class VoicePublic(BaseModel):
    id: str
    name: str
    description: str
    tags: list[str]
    language: str
    type: str                   # preset (hazır) · clone (kurum sesi; id sesin UUID'si)


class VoicesOut(BaseModel):
    voices: list[VoicePublic]


@router.get("/voices", response_model=VoicesOut)
async def voices(identity: ApiKeyIdentity = Depends(api_key), service: Speech = Depends(speech)):
    return VoicesOut(voices=[VoicePublic(id=v.id, name=v.name, description=v.description, tags=list(v.tags),
                                         language=v.language, type=v.kind)
                                for v in await service.voices(identity)])


@router.post("/speech", response_class=StreamingResponse,
             responses={200: {"content": {"audio/wav": {}, "audio/mpeg": {}, "audio/pcm": {}}}})
async def synthesize(body: SpeechIn, request: Request, identity: ApiKeyIdentity = Depends(api_key),
                     service: Speech = Depends(speech)):
    audio = await service.synthesize(identity, SpeechRequest(body.input, body.voice, body.response_format, body.speed,
                                                            body.normalize))
    return StreamingResponse(audio.chunks, media_type=audio.media_type, background=BackgroundTask(audio.aclose),
                             headers={"X-Hisar-Model": request.app.state.models.get("tts", "")})


@router.post("/normalize", response_model=NormalizeOut)
async def normalize(body: NormalizeIn, identity: ApiKeyIdentity = Depends(api_key), service: Speech = Depends(speech)):
    """Seslendirmede kullanılacak Türkçe okunuş ve değişen parçalar (model çağrısı yok, ücretsiz)."""
    result = await service.normalize(identity, body.input)
    return NormalizeOut(input=result.text, spoken=result.spoken, changes=[
        ChangePublic(start=c.start, end=c.end, original=c.original, spoken=c.spoken, source=c.source)
        for c in result.changes])


@router.post(
    "/transcriptions",
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"],
        "properties": {"file": {"type": "string", "format": "binary"}, "model": {"type": "string"},
                       "language": {"type": "string"}, "prompt": {"type": "string"},
                       "response_format": {"type": "string",
                                           "enum": ["json", "text", "srt", "verbose_json", "vtt"]},
                       "temperature": {"type": "number"},
                       "timestamp_granularities[]": {"type": "array", "items": {"type": "string",
                                                                                "enum": ["word", "segment"]}}},
    }}}}},
)
async def transcribe(request: Request, identity: ApiKeyIdentity = Depends(api_key),
                     service: Speech = Depends(speech)):
    """Yanıt istenen biçimde (varsayılan json: {"text": …}). Dosya boyutu kurum kısıtı `stt_file_max_bytes`."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    ceiling = await request.app.state.stt_ceiling(identity.tenant_id)
    if int(length) > ceiling + MULTIPART_OVERHEAD:
        raise AppError("audio_too_large", 413, f"Ses dosyası en fazla {ceiling} bayt")
    form = await request.form(max_files=1, max_fields=len(FORM_FIELDS) + 2)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        audio = await file.read()
        transcript = await service.transcribe(identity, TranscriptionRequest(
            audio, file.filename or "audio", file.content_type or "application/octet-stream",
            response_format=_text(form, "response_format") or "json", language=_text(form, "language"),
            prompt=_text(form, "prompt"), temperature=_number(form, "temperature"),
            timestamps=tuple(v for v in form.getlist("timestamp_granularities[]") if isinstance(v, str))))
    finally:
        await form.close()
    return Response(transcript.body, media_type=transcript.media_type,
                    headers={"X-Hisar-Model": request.app.state.models.get("stt", "")})


def _text(form, name: str) -> str | None:
    value = form.get(name)
    return (value.strip() or None) if isinstance(value, str) else None


def _number(form, name: str) -> float | None:
    value = _text(form, name)
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        raise AppError("validation_error", 422, f"{name} sayı olmalı") from None

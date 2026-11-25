"""Genel ses API'si (ADR-088, docs/03 › Ses API'si): OpenAI uyumlu, `Authorization: Bearer <müşterinin API anahtarı>`.
Traefik `api.*` altında yalnızca `/v1/audio/*` bu sürece gelir. Anahtar platformun `ApiKeys` sözleşmesiyle doğrulanır
(rag-service ile aynı yol). `model` alanı kabul edilir ama yok sayılır: model rolden gelir (OpenAI istemcileri
`whisper-1` / `tts-1` gönderir); kullanılan model `X-Hisar-Model` başlığında."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.datastructures import FormData, UploadFile

from hisar_core.errors import AppError, bind_tenant
from hisar_core.headers import MODEL_HEADER
from hisar_core.org_token import ORG_TOKEN_HEADER
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import (
    DEFAULT_VOICE,
    Detection,
    Speech,
    SpeechRequest,
    TranscriptionRequest,
    VoiceGender,
    VoiceTag,
)

router = APIRouter(prefix="/v1/audio")
MULTIPART_OVERHEAD = 64 * 1024
# Tek dosyalı multipart gövdenin OpenAPI tanımı (gövde elle okunur; toplu iş dosyası, rıza örneği)
FILE_UPLOAD_OPENAPI = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}}}}}
FORM_FIELDS = ("model", "language", "prompt", "response_format", "temperature", "timestamp_granularities[]")


async def api_key(request: Request) -> ApiKeyIdentity:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or not header[7:].strip():
        raise AppError("not_authenticated", 401, "Authorization: Bearer <API anahtarı> gerekli")
    identity = await request.app.state.api_keys.authenticate(header[7:].strip())
    if identity.needs_org_token:        # portal kullanıcısı (sesli görüşme): kişi Keycloak'ın belirtecinden (SG F2)
        identity = identity.bound_to(await request.app.state.org_tokens.verify(request.headers.get(ORG_TOKEN_HEADER)))
    bind_tenant(request, identity.tenant_id)
    return identity


def speech(request: Request) -> Speech:
    return request.app.state.speech


class SpeechIn(BaseModel):
    model: str | None = Field(default=None, max_length=100)          # yok sayılır (rol)
    input: str = Field(min_length=1, max_length=100_000)             # asıl sınır kurum kısıtı (tts_input_chars)
    voice: str = Field(default=DEFAULT_VOICE, max_length=40)        # eski kimlik eşanlamlı (§15 madde 35)
    response_format: str = "wav"
    speed: float = 1.0
    normalize: bool = True                                           # Türkçe okunuş (rakam, tutar, tarih, kısaltma)
    instructions: str | None = Field(default=None, max_length=500)   # ses tarifi / üslup (modele iletilir)
    stream: bool = False                                             # pcm parçaları, ilk parça hemen (ADR-089 ek 4)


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
    tags: list[VoiceTag]
    language: str
    type: str                   # preset (hazır) · clone (kurum sesi; id sesin UUID'si)
    gender: VoiceGender | None = None   # hazır seste tını


class VoicesOut(BaseModel):
    voices: list[VoicePublic]


class SynthesisPublic(BaseModel):
    """Seslendirme kaydı (metin ve ses yok)."""
    id: str
    voice: str
    voice_name: str
    channel: str                # api · studio · preview
    actor: str
    chars: int
    duration_ms: int
    created_at: str


class DetectionOut(BaseModel):
    watermarked: bool
    probability: float          # sesin izli kısmının payı (0–1)
    origin: str                 # tenant (bu kurum) · other (başka Hisar kurumu) · unknown (kod okunamadı) · none
    duration_ms: int
    matches: list[SynthesisPublic]   # origin=tenant: süresi yakın son seslendirmeler


def detection_out(d: Detection) -> DetectionOut:
    return DetectionOut(watermarked=d.watermarked, probability=d.probability, origin=d.origin,
                        duration_ms=d.duration_ms, matches=[
                            SynthesisPublic(id=str(m.id), voice=m.voice, voice_name=m.voice_name, channel=m.channel,
                                            actor=m.actor, chars=m.chars, duration_ms=m.duration_ms,
                                            created_at=m.created_at.isoformat()) for m in d.matches])


@router.get("/voices", response_model=VoicesOut)
async def voices(identity: ApiKeyIdentity = Depends(api_key), service: Speech = Depends(speech)):
    return VoicesOut(voices=[VoicePublic(id=v.id, name=v.name, description=v.description, tags=list(v.tags),
                                         language=v.language, type=v.kind, gender=v.gender)
                                for v in await service.voices(identity)])


@router.post("/speech", response_class=StreamingResponse,
             responses={200: {"content": {"audio/wav": {}, "audio/mpeg": {}, "audio/pcm": {}}}})
async def synthesize(body: SpeechIn, request: Request, identity: ApiKeyIdentity = Depends(api_key),
                     service: Speech = Depends(speech)):
    req = SpeechRequest(body.input, body.voice, body.response_format, body.speed, body.normalize,
                        body.instructions or None)
    audio = await (service.synthesize_stream(identity, req) if body.stream else service.synthesize(identity, req))
    return StreamingResponse(audio.chunks, media_type=audio.media_type, background=BackgroundTask(audio.aclose),
                             headers={MODEL_HEADER: request.app.state.models.get("tts", "")})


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
                    headers={MODEL_HEADER: request.app.state.models.get("stt", "")})


@router.post(
    "/detect", response_model=DetectionOut,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def detect(request: Request, identity: ApiKeyIdentity = Depends(api_key), service: Speech = Depends(speech)):
    """Bu ses bizde mi üretildi? Hisar seslendirmelerindeki filigranı okur (WAV, FLAC, MP3, OGG). İz kanıt değil:
    ağır işlenmiş seste kaybolabilir; 2 saniyeden kısa seste kurum kodu okunmaz (origin=unknown)."""
    audio = await read_upload(request, await request.app.state.stt_ceiling(identity.tenant_id))
    return detection_out(await service.detect(identity, audio))


async def read_upload(request: Request, ceiling: int) -> bytes:
    """Çok parçalı gövdedeki tek `file` alanının içeriği (`read_upload_file`)."""
    return (await read_upload_file(request, ceiling))[2]


async def read_upload_file(request: Request, ceiling: int) -> tuple[str, str, bytes]:
    """Çok parçalı gövdedeki tek `file` alanı: (dosya adı, içerik türü, gövde); boyut önce Content-Length'ten (gövde
    okunmadan) denetlenir."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    if int(length) > ceiling + MULTIPART_OVERHEAD:
        raise AppError("audio_too_large", 413, f"Ses dosyası en fazla {ceiling} bayt")
    form = await request.form(max_files=1, max_fields=2)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        return file.filename or "kayit", file.content_type or "application/octet-stream", await file.read()
    finally:
        await form.close()


def _text(form: FormData, name: str) -> str | None:
    value = form.get(name)
    return (value.strip() or None) if isinstance(value, str) else None


def _number(form: FormData, name: str) -> float | None:
    value = _text(form, name)
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        raise AppError("validation_error", 422, f"{name} sayı olmalı") from None

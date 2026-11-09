"""Ses Stüdyosu (SES S2): portaldan seslendirme, yazıya dökme ve Türkçe okunuş önizlemesi. Kurallar genel ses
API'siyle aynı servisten (`modules/voice`); burada yalnızca portal biçimi. Yetki: kurum üyesi."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.datastructures import UploadFile

from apps.portal_api.wiring.voice import get_speech, get_voice_caller
from hisar_core.errors import AppError
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import DEFAULT_VOICE, Speech, SpeechRequest, TranscriptionRequest

router = APIRouter(prefix="/voice")


class AvailabilityOut(BaseModel):
    stt: bool
    tts: bool


class VoiceOut(BaseModel):
    id: str
    name: str
    description: str
    tags: list[str]
    language: str
    kind: str                   # preset · clone (kurum sesi, S4)
    gender: str | None = None   # hazır seste kadin · erkek


class NormalizeIn(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)


class ChangeOut(BaseModel):
    start: int
    end: int
    original: str
    spoken: str
    source: str                 # rule · lexicon


class NormalizeOut(BaseModel):
    spoken: str
    changes: list[ChangeOut]


class SpeechIn(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)
    voice: str = Field(default=DEFAULT_VOICE, max_length=40)
    speed: float = 1.0
    normalize: bool = True
    response_format: str = "wav"
    instructions: str | None = Field(default=None, max_length=500)


@router.get("/availability", response_model=AvailabilityOut)
async def availability(_: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech)):
    a = service.availability()
    return AvailabilityOut(stt=a.stt, tts=a.tts)


@router.get("/voices", response_model=list[VoiceOut])
async def voices(caller: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech)):
    return [VoiceOut(id=v.id, name=v.name, description=v.description, tags=list(v.tags), language=v.language,
                     kind=v.kind, gender=v.gender) for v in await service.voices(caller)]


@router.post("/normalize", response_model=NormalizeOut)
async def normalize(body: NormalizeIn, caller: ApiKeyIdentity = Depends(get_voice_caller),
                    service: Speech = Depends(get_speech)):
    result = await service.normalize(caller, body.input)
    return NormalizeOut(spoken=result.spoken, changes=[ChangeOut(start=c.start, end=c.end, original=c.original,
                                                                 spoken=c.spoken, source=c.source)
                                                       for c in result.changes])


@router.post("/speech", response_class=StreamingResponse, responses={200: {"content": {"audio/wav": {}}}})
async def speech(body: SpeechIn, caller: ApiKeyIdentity = Depends(get_voice_caller),
                 service: Speech = Depends(get_speech)):
    audio = await service.synthesize(caller, SpeechRequest(body.input, body.voice, body.response_format, body.speed,
                                                           body.normalize, body.instructions or None))
    return StreamingResponse(audio.chunks, media_type=audio.media_type, background=BackgroundTask(audio.aclose))


@router.post(
    "/transcriptions",
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"],
        "properties": {"file": {"type": "string", "format": "binary"}, "language": {"type": "string"},
                       "prompt": {"type": "string"}},
    }}}}},
)
async def transcribe(request: Request, caller: ApiKeyIdentity = Depends(get_voice_caller),
                     service: Speech = Depends(get_speech)):
    """Stüdyo zaman damgalı sonucu ister (verbose_json, segment); dosya sınırı kurum kısıtı (stt_file_max_bytes)."""
    form = await request.form(max_files=1, max_fields=4)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        language, prompt = form.get("language"), form.get("prompt")
        transcript = await service.transcribe(caller, TranscriptionRequest(
            await file.read(), file.filename or "kayit.webm", file.content_type or "application/octet-stream",
            response_format="verbose_json", language=language if isinstance(language, str) and language else None,
            prompt=prompt if isinstance(prompt, str) and prompt.strip() else None, timestamps=("segment",)))
    finally:
        await form.close()
    return Response(transcript.body, media_type=transcript.media_type)

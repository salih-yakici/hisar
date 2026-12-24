"""Ses Stüdyosu (SES S2): portaldan seslendirme, yazıya dökme ve Türkçe okunuş önizlemesi. Kurallar genel ses
API'siyle aynı servisten (`modules/voice`); burada yalnızca portal biçimi. Yetki: kurum üyesi."""
from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.datastructures import UploadFile

from apps.portal_api.api.schemas import OutModel
from apps.portal_api.wiring.voice import get_speech, get_voice_caller
from hisar_core.errors import AppError
from modules.inference.contract import AudioStream
from modules.platform.contract import ApiKeyIdentity
from modules.voice.contract import (
    DEFAULT_VOICE,
    Speech,
    SpeechRequest,
    TranscriptionRequest,
    VoiceGender,
    VoiceKind,
    VoiceTag,
)

router = APIRouter(prefix="/voice")
NO_STORE = {"Cache-Control": "private, no-store"}      # dinleme yanıtı önbelleğe girmez (hazır ses dahil)


class AvailabilityOut(OutModel):
    stt: bool
    tts: bool


class VoiceOut(OutModel):
    id: str
    name: str
    description: str
    tags: list[VoiceTag]
    language: str
    kind: VoiceKind
    gender: VoiceGender | None = None   # hazır seste tını


class NormalizeIn(BaseModel):
    input: str = Field(min_length=1, max_length=100_000)


class ChangeOut(OutModel):
    start: int
    end: int
    original: str
    spoken: str
    source: str                 # rule · lexicon


class NormalizeOut(OutModel):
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
    return AvailabilityOut.model_validate(service.availability())


@router.get("/voices", response_model=list[VoiceOut])
async def voices(caller: ApiKeyIdentity = Depends(get_voice_caller), service: Speech = Depends(get_speech)):
    return [VoiceOut.model_validate(v) for v in await service.voices(caller)]


@router.post("/normalize", response_model=NormalizeOut)
async def normalize(body: NormalizeIn, caller: ApiKeyIdentity = Depends(get_voice_caller),
                    service: Speech = Depends(get_speech)):
    return NormalizeOut.model_validate(await service.normalize(caller, body.input))


@router.post("/speech", response_class=StreamingResponse, responses={200: {"content": {"audio/wav": {}}}})
async def speech(body: SpeechIn, caller: ApiKeyIdentity = Depends(get_voice_caller),
                 service: Speech = Depends(get_speech)):
    audio = await service.synthesize(caller, SpeechRequest(body.input, body.voice, body.response_format, body.speed,
                                                           body.normalize, body.instructions or None))
    return audio_response(audio)


@router.post("/voices/{voice_id}/preview", response_class=StreamingResponse,
             responses={200: {"content": {"audio/wav": {}}}})
async def listen(voice_id: Annotated[str, Path(max_length=40)], caller: ApiKeyIdentity = Depends(get_voice_caller),
                 service: Speech = Depends(get_speech)):
    """Sesi dinle (GSS): gövdesiz, metin sunucuda sabit. Hazır seste katalog örneği, kurum sesinde sabit cümlenin
    filigranlı seslendirmesi (ham örnek asla); kişi başına saatlik sınır. Kural serviste (`Speech.listen`)."""
    return audio_response(await service.listen(caller, voice_id), NO_STORE)


def audio_response(audio: AudioStream, headers: Mapping[str, str] | None = None) -> StreamingResponse:
    """Seslendirme akışı; kaynak akış bitince kapanır."""
    return StreamingResponse(audio.chunks, HTTPStatus.OK, headers, audio.media_type, BackgroundTask(audio.aclose))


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
    return Response(transcript.body, HTTPStatus.OK, None, transcript.media_type)

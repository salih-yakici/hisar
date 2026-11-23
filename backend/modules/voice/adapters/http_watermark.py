"""`Watermarker`'ın AudioSeal servisi uygulaması (SES S4b, ADR-088 eki; `infra/watermark`): `POST /embed?message=
&format=` (gövde WAV → izli ses, `X-Audio-Duration-Ms`) ve `POST /detect` (gövde ses → olasılık, kod, süre). Servis
yalnızca iç ağda (`watermark`), servis belirteciyle (SG F0.4), veri tutmaz. İçerik loglanmaz."""
from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.voice.ports import Marked, Reading

log = logging.getLogger("hisar.voice")
_UNAVAILABLE = ("watermark_unavailable", 502, "Ses filigran servisine ulaşılamadı; ses filigransız verilmez, biraz "
                                              "sonra tekrar dene")
_UNREADABLE = ("unreadable_audio", 422, "Ses dosyası okunamadı (WAV, FLAC, MP3 ya da OGG olmalı)")
_TOO_LARGE = ("audio_too_large", 413, "Ses dosyası çok büyük")


class HttpWatermarker:
    def __init__(self, http: httpx.AsyncClient, base_url: str, token: str, timeout_s: float = 120.0) -> None:
        self._http, self._base, self._token, self._timeout = http, base_url.rstrip("/"), token, timeout_s

    async def embed(self, audio: bytes, code: int, response_format: str) -> Marked:
        r = await self._call("/embed", audio, {"message": code, "format": response_format})
        return Marked(r.content, r.headers.get("content-type", "application/octet-stream"),
                      int(r.headers.get("x-audio-duration-ms", "0")))

    async def embed_pcm(self, pcm: bytes, code: int, rate: int) -> bytes:
        r = await self._call("/embed", pcm, {"message": code, "format": "pcm", "input_rate": rate})
        return r.content

    async def read(self, audio: bytes) -> Reading:
        body = (await self._call("/detect", audio, {})).json()
        return Reading(float(body["probability"]), int(body["message"]), int(body["duration_ms"]))

    async def _call(self, path: str, audio: bytes, params: dict[str, Any]) -> httpx.Response:
        try:
            r = await self._http.post(f"{self._base}{path}", content=audio, params=params, timeout=self._timeout,
                                      headers={"Content-Type": "application/octet-stream",
                                               SERVICE_TOKEN_HEADER: self._token})
        except httpx.HTTPError as exc:
            log.warning("voice.watermark_error", extra={"operation": path, "error_code": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY:
            raise AppError(*_UNREADABLE)
        if r.status_code == HTTPStatus.REQUEST_ENTITY_TOO_LARGE:
            raise AppError(*_TOO_LARGE)
        if r.status_code >= HTTPStatus.BAD_REQUEST:
            log.warning("voice.watermark_error", extra={"operation": path, "status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        return r

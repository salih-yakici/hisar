"""`AudioGateway`'in LiteLLM uygulaması (ADR-088): `/v1/audio/transcriptions` (çok parçalı) ve `/v1/audio/speech`.
voice-service kullanır; anahtar çağırandan (kurum anahtarı), model rol adıyla gelir; içerik loglanmaz.

LiteLLM v1.103.11 TTS yanıtını tamamlanınca gönderir (`stream` iletilmez; ADR-088 bilinen sınır) — burada akış olarak
okunur, geçit ileride akıtırsa kod değişmez."""
from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus

import httpx

from hisar_core.errors import Shared
from hisar_core.gateway_errors import raise_for_status, send
from modules.inference.contract import AudioStream


class LiteLLMAudio:
    def __init__(self, http: httpx.AsyncClient, timeout_s: float, base_url: str = "") -> None:
        """`base_url`: istemcinin kendi adresi yoksa (portal-api'nin ortak istemcisi) LiteLLM adresi."""
        self._http, self._timeout, self._base = http, timeout_s, base_url.rstrip("/")

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str, content_type: str,
                         fields: Mapping[str, str | list[str]]) -> tuple[bytes, str]:
        request = self._http.build_request(
            "POST", f"{self._base}/v1/audio/transcriptions", headers=_auth(key), timeout=self._timeout,
            data={"model": model, **fields}, files={"file": (filename, audio, content_type)})
        response = await send(self._http, request)
        _raise_for_status(response)
        return response.content, response.headers.get("content-type", "application/json")

    async def speech(self, key: str, model: str, body: Mapping[str, object]) -> AudioStream:
        request = self._http.build_request("POST", f"{self._base}/v1/audio/speech", headers=_auth(key),
                                           timeout=self._timeout, json={"model": model, **body})
        response = await send(self._http, request, stream=True)
        if response.status_code != HTTPStatus.OK:
            await response.aread()
            await response.aclose()
            _raise_for_status(response)
        return AudioStream(response.headers.get("content-type", "application/octet-stream"), response.aiter_bytes(),
                           response.aclose)


def _raise_for_status(r: httpx.Response) -> None:
    """Anahtar voice-service'te doğrulandı: geçidin 401 / 403'ü anahtarın bu modele izni olmadığı demektir (tek
    eşleme: hisar_core.gateway_errors)."""
    raise_for_status(r, denied=Shared.VOICE_MODEL_NOT_ALLOWED)


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}

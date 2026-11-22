"""`AudioGateway`'in LiteLLM uygulaması (ADR-088): `/v1/audio/transcriptions` (çok parçalı) ve `/v1/audio/speech`.
voice-service kullanır; anahtar çağırandan (kurum anahtarı), model rol adıyla gelir; içerik loglanmaz.

LiteLLM v1.103.4 TTS yanıtını tamamlanınca gönderir (`stream` iletilmez; ADR-088 bilinen sınır) — burada akış olarak
okunur, geçit ileride akıtırsa kod değişmez."""
from __future__ import annotations

from collections.abc import Mapping

import httpx

from hisar_core.errors import AppError
from modules.inference.contract import AudioStream

_UNAVAILABLE = ("gateway_unavailable", 502, "Model geçidi yanıt vermiyor")
_TIMEOUT = ("model_timeout", 504, "Ses modeli zamanında yanıt vermedi")


class LiteLLMAudio:
    def __init__(self, http: httpx.AsyncClient, timeout_s: float, base_url: str = "") -> None:
        """`base_url`: istemcinin kendi adresi yoksa (portal-api'nin ortak istemcisi) LiteLLM adresi."""
        self._http, self._timeout, self._base = http, timeout_s, base_url.rstrip("/")

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str, content_type: str,
                         fields: Mapping[str, str | list[str]]) -> tuple[bytes, str]:
        request = self._http.build_request(
            "POST", f"{self._base}/v1/audio/transcriptions", headers=_auth(key), timeout=self._timeout,
            data={"model": model, **fields}, files={"file": (filename, audio, content_type)})
        response = await _send(self._http, request)
        _raise_for_status(response)
        return response.content, response.headers.get("content-type", "application/json")

    async def speech(self, key: str, model: str, body: Mapping[str, object]) -> AudioStream:
        request = self._http.build_request("POST", f"{self._base}/v1/audio/speech", headers=_auth(key),
                                           timeout=self._timeout, json={"model": model, **body})
        response = await _send(self._http, request, stream=True)
        if response.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
            await response.aread()
            await response.aclose()
            _raise_for_status(response)
        return AudioStream(response.headers.get("content-type", "application/octet-stream"), response.aiter_bytes(),
                           response.aclose)


async def _send(http: httpx.AsyncClient, request: httpx.Request, stream: bool = False) -> httpx.Response:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    try:
        return await http.send(request, stream=stream)
    except httpx.TimeoutException as exc:
        raise AppError(*_TIMEOUT) from exc
    except httpx.HTTPError as exc:
        raise AppError(*_UNAVAILABLE) from exc


def _raise_for_status(r: httpx.Response) -> None:
    """LiteLLM yanıtı → AppError (docs/03 hata kodları). Anahtar voice-service'te doğrulandı: geçidin 401 / 403'ü
    anahtarın bu modele izni olmadığı demektir."""
    if r.status_code == 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
        return
    if r.status_code in (401, 403):
        raise AppError("voice_model_not_allowed", 403, "Bu anahtarın ses modeline erişim izni yok")
    if r.status_code == 429:  # noqa: PLR2004 DZ2 taban (ADR-094)
        if _is_budget(r):
            raise AppError("budget_exceeded", 429, "Bütçe doldu; dönem başında yenilenir")
        raise AppError("quota_exceeded", 429, "Hız sınırı aşıldı")
    if r.status_code in (408, 504):
        raise AppError(*_TIMEOUT)
    if r.status_code >= 500:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise AppError(*_UNAVAILABLE)
    if _is_budget(r):           # LiteLLM bütçe aşımını 400 ile de döndürebiliyor
        raise AppError("budget_exceeded", 429, "Bütçe doldu; dönem başında yenilenir")
    raise AppError("gateway_rejected", 400, "Ses isteği model geçidi tarafından reddedildi")


def _is_budget(r: httpx.Response) -> bool:
    try:
        error = r.json().get("error") or {}
    except ValueError:
        return False
    return error.get("type") == "budget_exceeded" or "budget has been exceeded" in str(error.get("message", "")).lower()


def _auth(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}

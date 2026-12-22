"""`SpeakerRegistry`'nin vLLM-Omni uygulaması (ADR-088 eki, S4): modelin ses kayıt defteri (v0.26.0) —
`GET /v1/audio/voices` (`uploaded_voices`), `POST /v1/audio/voices` (çok parçalı: `audio_sample`, `name`,
`consent`), `DELETE /v1/audio/voices/{ad}`. Yüklenen ses GPU sunucusunun diskinde kalır, açılışta geri yüklenir.

Yönetim çağrısıdır (seslendirme LiteLLM'den, `voice=<ad>`): adres `models.toml`'dan (`omni = true` modelin portu),
vLLM'de kimlik yok, erişim güvenlik duvarıyla (docs/08). İçerik loglanmaz."""
from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

import httpx

from hisar_core.errors import AppError
from modules.inference.contract import ModelCatalog
from modules.inference.domain.providers import VLLM_HOST

log = logging.getLogger("hisar.inference")
_UNAVAILABLE = ("voice_engine_unavailable", 502, "Ses modelinin kayıt defterine ulaşılamadı; biraz sonra tekrar dene")


class OmniSpeakers:
    def __init__(self, http: httpx.AsyncClient, base_url: str, api_key: str = "", timeout_s: float = 60.0) -> None:
        self._http, self._base, self._timeout = http, base_url.rstrip("/"), timeout_s
        self._auth = {"Authorization": f"Bearer {api_key}"} if api_key else {}       # SG F0.4: vLLM anahtarı

    async def names(self) -> set[str]:
        r = await self._call("GET", "/v1/audio/voices")
        uploaded: list[Any] = r.json().get("uploaded_voices") or []
        return {v if isinstance(v, str) else str(v.get("name", "")) for v in uploaded} - {""}

    async def upload(self, name: str, audio: bytes, filename: str, content_type: str, consent: str) -> None:
        await self._call("POST", "/v1/audio/voices", data={"name": name, "consent": consent},
                         files={"audio_sample": (filename, audio, content_type)})

    async def delete(self, name: str) -> None:
        await self._call("DELETE", f"/v1/audio/voices/{name}", missing_ok=True)

    async def _call(self, method: str, path: str, *, missing_ok: bool = False, **kwargs: Any) -> httpx.Response:
        try:
            r = await self._http.request(method, f"{self._base}{path}", timeout=self._timeout, headers=self._auth,
                                         **kwargs)
        except httpx.HTTPError as exc:
            log.warning("voice.registry_error", extra={"operation": method, "error_code": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc
        if r.status_code == HTTPStatus.NOT_FOUND and missing_ok:
            return r
        if r.status_code >= HTTPStatus.BAD_REQUEST:
            log.warning("voice.registry_error", extra={"operation": method, "status": r.status_code})
            raise AppError(*_UNAVAILABLE)
        return r


def speaker_registry(cat: ModelCatalog, http: httpx.AsyncClient, api_key: str = "") -> OmniSpeakers | None:
    """TTS modeli vLLM-Omni değilse (yerel Ollama, rol yok) None: kurum sesi seslendirilemez, akış çalışır."""
    if not has_speaker_registry(cat):
        return None
    return OmniSpeakers(http, f"http://{VLLM_HOST}:{cat.model('tts').spec['port']}", api_key)


def has_speaker_registry(cat: ModelCatalog) -> bool:
    """Kurulumda modelin ses kayıt defteri var mı (`speaker_registry` None değil); istemci kurmadan, açılışta (GSS)."""
    return cat.backend == "vllm" and cat.has("tts") and bool(cat.model("tts").spec.get("omni"))

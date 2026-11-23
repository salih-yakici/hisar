"""`SpeechStreamer`'ın vLLM-Omni uygulaması (ADR-089 ek 4): `POST /v1/audio/speech` `stream: true` ile ses SSE
olaylarıyla gelir — `event: speech.audio.delta`, `data: {"type": "speech.audio.delta", "audio": <base64 PCM>}` —
bitiş `speech.audio.done`. Parçalar çözülüp başlıksız PCM olarak verilir (VoxCPM2: 48 kHz, 16 bit, tek kanal).

Mimari istisna: LiteLLM `/audio/speech` sesi tamponlar (ilk bayt = toplam süre, 2026-11-14 ölçümü), geçiş ucunda
kimlik doğrulama Enterprise; akışlı TTS bu yüzden zorunlu olarak modele doğrudan gider. Adres `models.toml`'dan
(`omni = true` modelin portu), vLLM'de kimlik yok, erişim güvenlik duvarıyla (docs/08). İçerik loglanmaz."""
from __future__ import annotations

import base64
import binascii
import json
import logging
from collections.abc import AsyncIterator
from http import HTTPStatus

import httpx

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.inference.contract import ModelCatalog
from modules.inference.domain.providers import VLLM_HOST

log = logging.getLogger("hisar.inference")
_UNAVAILABLE = ("speech_unavailable", 502, "Ses modeline ulaşılamadı; biraz sonra tekrar dene")
RATE = 48_000


class OmniSpeechStream:
    rate = RATE

    def __init__(self, http: httpx.AsyncClient, base_url: str, model: str, api_key: str = "",
                 timeout_s: float = 60.0) -> None:
        self._http, self._base, self._model, self._timeout = http, base_url.rstrip("/"), model, timeout_s
        self._auth = {"Authorization": f"Bearer {api_key}"} if api_key else {}       # SG F0.4: vLLM anahtarı

    async def stream(self, text: str, voice: str, speed: float | None = None) -> AsyncIterator[bytes]:
        body: dict[str, object] = {"model": self._model, "input": text, "voice": voice, "response_format": "pcm",
                                   "stream": True}
        if speed is not None:
            body["speed"] = speed
        try:
            async with self._http.stream("POST", f"{self._base}/v1/audio/speech", json=body, headers=self._auth,
                                         timeout=self._timeout) as r:
                if r.status_code >= HTTPStatus.BAD_REQUEST:
                    log.warning("voice.stream_error", extra={"status": r.status_code})
                    raise AppError(*_UNAVAILABLE)
                async for line in r.aiter_lines():
                    chunk = parse_event(line)
                    if chunk is None:
                        continue
                    if chunk == b"":
                        return
                    yield chunk
        except httpx.HTTPError as exc:
            log.warning("voice.stream_error", extra={"error_code": type(exc).__name__})
            raise AppError(*_UNAVAILABLE) from exc


def parse_event(line: str) -> bytes | None:
    """SSE satırı → ses parçası; olay dışı satır None, bitiş olayı b"" (akış biter)."""
    if not line.startswith("data:"):
        return None
    payload = line[5:].strip()
    if payload == "[DONE]":
        return b""
    try:
        event = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not is_object(event):
        return None
    kind, audio = event.get("type"), event.get("audio")
    if kind == "speech.audio.done":
        return b""
    if kind != "speech.audio.delta" or not isinstance(audio, str):
        return None
    try:
        data = base64.b64decode(audio, validate=True)
    except (binascii.Error, ValueError):
        return None
    return data or None                      # boş parça bitiş sayılmaz (bitiş yalnızca done olayı)


def speech_streamer(cat: ModelCatalog, http: httpx.AsyncClient, api_key: str = "") -> OmniSpeechStream | None:
    """TTS modeli vLLM-Omni değilse (yerel Ollama, rol yok) None: akışlı seslendirme kapalı, akışsız yol çalışır."""
    if cat.backend != "vllm" or not cat.has("tts"):
        return None
    spec = cat.model("tts").spec
    if not spec.get("omni"):
        return None
    return OmniSpeechStream(http, f"http://{VLLM_HOST}:{spec['port']}", cat.name("tts"), api_key)

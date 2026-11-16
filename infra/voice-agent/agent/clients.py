"""Hisar servislerine istemci (kişinin kısa ömürlü portal anahtarıyla, ADR-009): yazıya dökme ve seslendirme
voice-service'ten (kurum sözlüğü, filigran, kayıt orada), cevap agent-service'ten (harness: kurallar, onay, bütçe;
kanal `voice` — yazma araçları yok). İçerik loglanmaz."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class ToolStarted:
    """Akışta araç başladı (bekleme ifadeleri, göç 0096): sıradaki sesli ara cümle (`say`)."""
    say: str


class HisarError(Exception):
    """Servis hatası; `code` docs/03 hata kodu (içerik yok)."""

    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.code, self.status = code, status


def _error(r: httpx.Response) -> HisarError:
    try:
        code = str(r.json().get("error", {}).get("code") or "unexpected_error")
    except ValueError:
        code = "unexpected_error"
    return HisarError(code, r.status_code)


class HisarClient:
    def __init__(self, http: httpx.AsyncClient, voice_url: str, agent_url: str, key: str) -> None:
        self._http, self._voice, self._agent = http, voice_url.rstrip("/"), agent_url.rstrip("/")
        self._auth = {"Authorization": f"Bearer {key}"}

    async def transcribe(self, wav: bytes, language: str | None = "tr") -> str:
        data = {"response_format": "json", **({"language": language} if language else {})}
        r = await self._http.post(f"{self._voice}/v1/audio/transcriptions", headers=self._auth, data=data,
                                  files={"file": ("tur.wav", wav, "audio/wav")}, timeout=60)
        if r.status_code != 200:
            raise _error(r)
        return str(r.json().get("text") or "").strip()

    async def speak(self, text: str, voice: str) -> bytes:
        """Ham PCM (16 bit, 48 kHz, tek kanal), filigranlı."""
        r = await self._http.post(f"{self._voice}/v1/audio/speech", headers=self._auth, timeout=60,
                                  json={"input": text, "voice": voice, "response_format": "pcm"})
        if r.status_code != 200:
            raise _error(r)
        return r.content

    async def speak_stream(self, text: str, voice: str) -> AsyncIterator[bytes]:
        """Akışlı seslendirme (ADR-089 ek 4): filigranlı PCM parçaları ilk parça hemen; 16 bit örnek sınırında
        verilir. Kurulumda akış yoksa HisarError(streaming_unavailable)."""
        request = self._http.build_request("POST", f"{self._voice}/v1/audio/speech", headers=self._auth, timeout=60,
                                           json={"input": text, "voice": voice, "response_format": "pcm",
                                                 "stream": True})
        r = await self._http.send(request, stream=True)
        try:
            if r.status_code != 200:
                await r.aread()
                raise _error(r)
            carry = b""
            async for data in r.aiter_bytes():
                data, carry = carry + data, b""
                if len(data) % 2:
                    data, carry = data[:-1], data[-1:]
                if data:
                    yield data
        finally:
            await r.aclose()

    async def chat(self, assistant: str, messages: list[dict]) -> AsyncIterator[str | ToolStarted]:
        """Harness'ın akışlı cevabı (OpenAI SSE): metin parçaları ve araç başladı olayları (`hisar` parçası,
        `step_started`). Kanal `voice`: yalnızca portal anahtarıyla geçerli."""
        # agent-service asistanı "assistant:<kısa ad>" model adıyla tanır (portal model_name ile aynı)
        body = {"model": f"assistant:{assistant}", "messages": messages, "stream": True,
                "metadata": {"hisar_channel": "voice"}}
        request = self._http.build_request("POST", f"{self._agent}/v1/chat/completions", json=body, timeout=120,
                                           headers=self._auth)
        r = await self._http.send(request, stream=True)
        try:
            if r.status_code != 200:
                await r.aread()
                raise _error(r)
            async for line in r.aiter_lines():
                line = line.strip()
                if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                    continue
                try:
                    chunk = json.loads(line[5:])
                except ValueError:
                    continue
                if chunk.get("error"):
                    err = chunk["error"] if isinstance(chunk["error"], dict) else {}
                    raise HisarError(str(err.get("code") or "unexpected_error"), 502)
                hisar = chunk.get("hisar")
                if isinstance(hisar, dict) and hisar.get("type") == "step_started":
                    if isinstance(hisar.get("say"), str) and hisar["say"].strip():
                        yield ToolStarted(hisar["say"].strip())
                    continue
                for choice in chunk.get("choices") or []:
                    if delta := (choice.get("delta") or {}).get("content"):
                        yield delta
        finally:
            await r.aclose()

    async def record_call(self, summary: dict) -> None:
        """Görüşmenin kaydı (üst veri, ölçüler, turlar) voice-service'e; iç uç, Traefik'ten açılmaz."""
        r = await self._http.post(f"{self._voice}/internal/voice/calls", headers=self._auth, json=summary, timeout=10)
        if r.status_code not in (200, 201, 204):
            raise _error(r)

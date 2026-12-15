"""Hisar servislerine istemci (kişinin kısa ömürlü portal anahtarıyla, ADR-009): yazıya dökme ve seslendirme
voice-service'ten (kurum sözlüğü, filigran, kayıt orada), cevap agent-service'ten (harness: kurallar, onay, bütçe;
kanal `voice` — yazma araçları yok). İçerik loglanmaz."""
from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class ToolStarted:
    """Akışta araç başladı (bekleme ifadeleri, göç 0096): sıradaki sesli ara cümle (`say`)."""
    say: str


@dataclass(frozen=True)
class RunStep:
    """Akışta biten araç adımı (harness `step`; mühürlü ajanda sunucuda ayıklanmış): Playground çalışma paneli için."""
    step: dict


@dataclass(frozen=True)
class RunDone:
    """Cevabın sonu: adımlar, kaynaklar, bulunamadı bilgisi, kullanım (yazı modu cevap üst verisinin alt kümesi)."""
    reply: dict


REPLY_KEYS = ("answer", "sources", "steps", "not_found", "files")
OUTPUT_MAX = 4000                                   # adım çıktısı (portal sohbetiyle aynı sınır)


def _step(d: dict) -> dict:
    out = {k: v for k, v in d.items() if k != "type"}
    if isinstance(out.get("output"), str):
        out["output"] = out["output"][:OUTPUT_MAX]
    if isinstance(out.get("steps"), list):
        out["steps"] = [_step(c) for c in out["steps"] if isinstance(c, dict)]
    return out


def _reply(chunk: dict) -> dict:
    meta = chunk.get("metadata") if isinstance(chunk.get("metadata"), dict) else {}
    reply = {k: meta[k] for k in REPLY_KEYS if k in meta}
    reply["steps"] = [_step(s) for s in reply.get("steps") or [] if isinstance(s, dict)]
    reply.setdefault("sources", [])
    reply.setdefault("answer", "")
    if isinstance(chunk.get("usage"), dict):
        reply["usage"] = chunk["usage"]
    return reply


class HisarError(Exception):
    """Servis hatası; `code` docs/03 hata kodu. `tenant` işaretliyse (`details` içinde
    `{field: "message", issue: "tenant"}`, KYR) `message` kurumun yazdığı metindir ve aynen okunur; işaretsiz ileti
    taşınmaz. Loga yalnızca kod yazılır (içerik loglanmaz)."""

    def __init__(self, code: str, status: int, message: str = "", tenant: bool = False) -> None:
        super().__init__(code)
        self.code, self.status, self.message, self.tenant = code, status, message, tenant


def _from_body(error: object, status: int) -> HisarError:
    err = error if isinstance(error, dict) else {}
    code = str(err.get("code") or "unexpected_error")
    details = err.get("details") if isinstance(err.get("details"), list) else []
    tenant = any(isinstance(d, dict) and d.get("field") == "message" and d.get("issue") == "tenant" for d in details)
    message = err.get("message") if isinstance(err.get("message"), str) else ""
    return HisarError(code, status, message.strip(), True) if tenant and message.strip() else HisarError(code, status)


def _error(r: httpx.Response) -> HisarError:
    try:
        body = r.json()
    except ValueError:
        body = None
    return _from_body(body.get("error") if isinstance(body, dict) else None, r.status_code)


SERVICE_TOKEN_HEADER = "x-hisar-service-token"


async def phone_session(http: httpx.AsyncClient, portal_url: str, portal_token: str, number: str) -> bytes:
    """Telefon bileti (TEL, ADR-106): portal-api numarayı kuruma ve asistana çözer, kişisiz kısa ömürlü anahtar basar
    (servis belirteciyle; oturum yok). Gövde tarayıcı biletiyle aynı alanlar + `channel: phone`; anahtar ve numara
    loglanmaz. Ret: HisarError (ör. `not_found`, `rate_limited` 429, `voice_channel_off` 409)."""
    r = await http.post(f"{portal_url.rstrip('/')}/voice/agent/phone-sessions", json={"number": number},
                        headers={SERVICE_TOKEN_HEADER: portal_token}, timeout=10)
    if r.status_code != 200:
        raise _error(r)
    return r.content


ORG_TOKEN_HEADER = "x-hisar-org-token"
_RENEW_BEFORE_S = 60            # belirteç bitmeden yenilenir (yolda düşmesin)


class HisarClient:
    def __init__(self, http: httpx.AsyncClient, voice_url: str, agent_url: str, key: str,
                 renew: str | None = None, portal_url: str = "", portal_token: str = "",
                 clock: Callable[[], float] = time.monotonic) -> None:
        """`renew` (SG F2): biletin yenileme yetkisi — kurum belirteci (5 dk) bitince portal-api'den taze belirteç
        alınır (servis belirteciyle); kişinin oturumu kapandıysa 401 ve görüşme biter."""
        self._http, self._voice, self._agent = http, voice_url.rstrip("/"), agent_url.rstrip("/")
        self._auth = {"Authorization": f"Bearer {key}"}
        self._renew, self._portal, self._portal_token = renew, portal_url.rstrip("/"), portal_token
        self._org_token, self._org_exp, self._clock = "", 0.0, clock

    async def _headers(self) -> dict[str, str]:
        if not self._renew:
            return self._auth
        if self._clock() > self._org_exp - _RENEW_BEFORE_S:
            r = await self._http.post(f"{self._portal}/voice/agent/org-token", json={"renew": self._renew},
                                      headers={SERVICE_TOKEN_HEADER: self._portal_token}, timeout=10)
            if r.status_code != 200:
                raise _error(r)
            body = r.json()
            self._org_token = str(body["token"])
            self._org_exp = self._clock() + int(body.get("expires_in") or 0)     # portal kalan ömrü söyler
        return {**self._auth, ORG_TOKEN_HEADER: self._org_token}

    async def transcribe(self, wav: bytes, language: str | None = "tr") -> str:
        data = {"response_format": "json", **({"language": language} if language else {})}
        r = await self._http.post(f"{self._voice}/v1/audio/transcriptions", headers=await self._headers(),
                                  data=data,
                                  files={"file": ("tur.wav", wav, "audio/wav")}, timeout=60)
        if r.status_code != 200:
            raise _error(r)
        return str(r.json().get("text") or "").strip()

    async def speak(self, text: str, voice: str) -> bytes:
        """Ham PCM (16 bit, 48 kHz, tek kanal), filigranlı."""
        r = await self._http.post(f"{self._voice}/v1/audio/speech", headers=await self._headers(), timeout=60,
                                  json={"input": text, "voice": voice, "response_format": "pcm"})
        if r.status_code != 200:
            raise _error(r)
        return r.content

    async def speak_stream(self, text: str, voice: str) -> AsyncIterator[bytes]:
        """Akışlı seslendirme (ADR-089 ek 4): filigranlı PCM parçaları ilk parça hemen; 16 bit örnek sınırında
        verilir. Kurulumda akış yoksa HisarError(streaming_unavailable)."""
        request = self._http.build_request("POST", f"{self._voice}/v1/audio/speech", headers=await self._headers(),
                                           timeout=60, json={"input": text, "voice": voice, "response_format": "pcm",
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

    async def chat(self, assistant: str, messages: list[dict]) -> AsyncIterator[str | ToolStarted | RunStep | RunDone]:
        """Harness'ın akışlı cevabı (OpenAI SSE): metin parçaları, araç başladı (`hisar` parçası, `step_started`),
        biten adım (`step`) ve cevabın üst verisi (son parça `metadata`). Kanal `voice`: yalnızca portal anahtarıyla."""
        # agent-service asistanı "assistant:<kısa ad>" model adıyla tanır (portal model_name ile aynı)
        body = {"model": f"assistant:{assistant}", "messages": messages, "stream": True,
                "metadata": {"hisar_channel": "voice"}}
        request = self._http.build_request("POST", f"{self._agent}/v1/chat/completions", json=body, timeout=120,
                                           headers=await self._headers())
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
                    raise _from_body(chunk["error"], 502)
                hisar = chunk.get("hisar")
                if isinstance(hisar, dict) and hisar.get("type") == "step_started":
                    if isinstance(hisar.get("say"), str) and hisar["say"].strip():
                        yield ToolStarted(hisar["say"].strip())
                    continue
                if isinstance(hisar, dict) and hisar.get("type") == "step" and isinstance(hisar.get("tool"), str):
                    yield RunStep(_step(hisar))
                    continue
                if isinstance(chunk.get("metadata"), dict):
                    yield RunDone(_reply(chunk))
                for choice in chunk.get("choices") or []:
                    if delta := (choice.get("delta") or {}).get("content"):
                        yield delta
        finally:
            await r.aclose()

    async def record_call(self, summary: dict) -> None:
        """Görüşmenin kaydı (üst veri, ölçüler, turlar) voice-service'e; iç uç, Traefik'ten açılmaz."""
        r = await self._http.post(f"{self._voice}/internal/voice/calls", headers=await self._headers(), json=summary,
                                  timeout=10)
        if r.status_code not in (200, 201, 204):
            raise _error(r)

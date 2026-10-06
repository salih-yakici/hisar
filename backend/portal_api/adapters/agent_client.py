"""AssistantGateway'in agent-service uygulaması: OpenAI uyumlu uç, kiracının portal sohbet anahtarı."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from hisar_core.errors import AppError
from portal_api.domain.chat import (
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatMessage,
    ChatProgress,
    ChatSource,
    ChatStep,
    ChatUsage,
)

_UNAVAILABLE = ("assistant_unavailable", 502)


class AgentServiceClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, timeout_s: float) -> None:
        self._http, self._url, self._timeout = http, base_url.rstrip("/"), timeout_s

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict,
                  system: str | None = None, temperature: float | None = None) -> ChatAnswer:
        body = _body(assistant, messages, metadata, system, temperature)
        try:
            r = await self._http.post(
                f"{self._url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") from None
        _raise_for(r)
        body = r.json()
        meta = body.get("metadata") or {}
        return ChatAnswer(
            answer=body["choices"][0]["message"].get("content") or "",
            sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                     s.get("page_from")) for s in meta.get("sources", [])),
            steps=_steps(meta),
            usage=_usage(body.get("usage")),
        )


    async def stream(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict,
                     system: str | None = None, temperature: float | None = None) -> AsyncIterator[ChatEvent]:
        """Gerçek akış: metin parçaları, araç adımları, sonda yetkili cevap (agent `metadata.answer`).
        Hata akış başlamadan HTTP durumuyla, akış ortasında hata parçasıyla gelir — ikisi de AppError."""
        body = _body(assistant, messages, metadata, system, temperature) | {
            "stream": True, "stream_options": {"include_usage": True}}
        request = self._http.build_request("POST", f"{self._url}/v1/chat/completions", json=body, timeout=self._timeout,
                                           headers={"Authorization": f"Bearer {api_key}"})
        try:
            r = await self._http.send(request, stream=True)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") from None
        try:
            if r.status_code != 200:
                await r.aread()
                _raise_for(r)
            text: list[str] = []
            usage, meta = None, {}
            buffer = ""
            async for piece in r.aiter_text():
                buffer += piece
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                        continue
                    try:
                        chunk = json.loads(line[5:])
                    except ValueError:
                        continue
                    if chunk.get("error"):
                        err = chunk["error"] if isinstance(chunk["error"], dict) else {}
                        code = str(err.get("code", ""))
                        if code == "content_blocked":
                            raise AppError("content_blocked", 400, str(err.get("message") or "")[:200])
                        raise AppError(*_UNAVAILABLE, f"Akış kesildi ({code})")
                    if isinstance(chunk.get("hisar"), dict) and chunk["hisar"].get("type") == "step":
                        h = chunk["hisar"]
                        yield ChatProgress(_step(h, str(h.get("tool", ""))))
                    for choice in chunk.get("choices") or []:
                        delta = (choice.get("delta") or {}).get("content")
                        if delta:
                            text.append(delta)
                            yield ChatDelta(delta)
                    usage = _usage(chunk.get("usage")) or usage
                    meta = chunk.get("metadata") or meta
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Akış kesildi: {type(exc).__name__}") from None
        finally:
            await r.aclose()
        yield ChatAnswer(
            answer=str(meta.get("answer") or "".join(text)),
            sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                     s.get("page_from")) for s in meta.get("sources", [])),
            steps=_steps(meta),
            usage=usage)


def _body(model: str, messages: list[ChatMessage], metadata: dict, system: str | None,
          temperature: float | None) -> dict:
    wire = [{"role": m.role, "content": m.content} for m in messages]
    body: dict = {"model": model, "messages": [{"role": "system", "content": system}, *wire] if system else wire,
                  "metadata": metadata}
    if temperature is not None:
        body["temperature"] = temperature
    return body


def _raise_for(r: httpx.Response) -> None:
    code = _error_code(r)
    if r.status_code == 401:
        raise AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if code == "budget_exceeded":        # kurumun aylık bütçesi (ADR-030)
        raise AppError("budget_exceeded", 429, "Kurumun aylık bütçesi doldu")
    if code in ("agent_busy", "quota_exceeded", "rate_limited"):
        raise AppError("agent_busy" if code == "agent_busy" else "rate_limited", 429,
                       "Asistan şu an meşgul; biraz sonra tekrar dene")
    if code == "content_blocked":       # koruma kuralı (ADR-019): mesaj bizim, ham LiteLLM değil
        raise AppError("content_blocked", 400, _error_message(r) or "İleti kurumun koruma kuralına takıldı")
    if r.status_code >= 400:
        raise AppError(*_UNAVAILABLE, f"Asistan servisi HTTP {r.status_code} ({code})")


def _usage(raw: object) -> ChatUsage | None:
    if not isinstance(raw, dict):
        return None
    try:
        return ChatUsage(int(raw.get("prompt_tokens") or 0), int(raw.get("completion_tokens") or 0))
    except (TypeError, ValueError):
        return None


def _error_message(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", {}).get("message", ""))[:200]
    except ValueError:
        return ""


def _error_code(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", {}).get("code", ""))
    except ValueError:
        return ""


def _step(d: dict, tool: str) -> ChatStep:
    return ChatStep(tool, d.get("arguments") or {}, bool(d.get("ok")))


def _steps(meta: dict) -> tuple[ChatStep, ...]:
    return tuple(_step(s, s["tool"]) for s in meta.get("steps", []))

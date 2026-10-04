"""AssistantGateway'in agent-service uygulaması: OpenAI uyumlu uç, kiracının portal sohbet anahtarı."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError
from portal_api.domain.chat import ChatAnswer, ChatMessage, ChatSource, ChatStep, ChatUsage

_UNAVAILABLE = ("assistant_unavailable", 502)


class AgentServiceClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, timeout_s: float) -> None:
        self._http, self._url, self._timeout = http, base_url.rstrip("/"), timeout_s

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict,
                  system: str | None = None, temperature: float | None = None) -> ChatAnswer:
        wire = [{"role": m.role, "content": m.content} for m in messages]
        body: dict = {"model": assistant, "messages": [{"role": "system", "content": system}, *wire] if system else wire,
                      "metadata": metadata}
        if temperature is not None:
            body["temperature"] = temperature
        try:
            r = await self._http.post(
                f"{self._url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=body,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") from None
        code = _error_code(r)
        if r.status_code == 401:
            raise AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
        if code in ("agent_busy", "quota_exceeded", "rate_limited"):
            raise AppError("agent_busy" if code == "agent_busy" else "rate_limited", 429,
                           "Asistan şu an meşgul; biraz sonra tekrar dene")
        if code == "content_blocked":       # koruma kuralı (ADR-019): mesaj bizim, ham LiteLLM değil
            raise AppError("content_blocked", 400, _error_message(r) or "İleti kurumun koruma kuralına takıldı")
        if r.status_code >= 400:
            raise AppError(*_UNAVAILABLE, f"Asistan servisi HTTP {r.status_code} ({code})")
        body = r.json()
        meta = body.get("metadata") or {}
        return ChatAnswer(
            answer=body["choices"][0]["message"].get("content") or "",
            sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                     s.get("page_from")) for s in meta.get("sources", [])),
            steps=tuple(ChatStep(s["tool"], s.get("arguments") or {}, bool(s.get("ok"))) for s in meta.get("steps", [])),
            usage=_usage(body.get("usage")),
        )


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

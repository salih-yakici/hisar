"""AssistantGateway'in agent-service uygulaması: OpenAI uyumlu uç, kiracının portal sohbet anahtarı."""
from __future__ import annotations

from uuid import UUID

import httpx

from hisar_core.errors import AppError
from portal_api.domain.chat import ChatAnswer, ChatMessage, ChatSource, ChatStep

_UNAVAILABLE = ("assistant_unavailable", 502)


class AgentServiceClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, timeout_s: float) -> None:
        self._http, self._url, self._timeout = http, base_url.rstrip("/"), timeout_s

    async def ask(self, api_key: str, assistant: str, collection_ids: list[UUID],
                  messages: list[ChatMessage]) -> ChatAnswer:
        try:
            r = await self._http.post(
                f"{self._url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": assistant, "messages": [{"role": m.role, "content": m.content} for m in messages],
                      "metadata": {"collection_ids": [str(c) for c in collection_ids]}},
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
        if r.status_code >= 400:
            raise AppError(*_UNAVAILABLE, f"Asistan servisi HTTP {r.status_code} ({code})")
        body = r.json()
        meta = body.get("metadata") or {}
        return ChatAnswer(
            answer=body["choices"][0]["message"].get("content") or "",
            sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                     s.get("page_from")) for s in meta.get("sources", [])),
            steps=tuple(ChatStep(s["tool"], s.get("arguments") or {}, bool(s.get("ok"))) for s in meta.get("steps", [])),
        )


def _error_code(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", {}).get("code", ""))
    except ValueError:
        return ""

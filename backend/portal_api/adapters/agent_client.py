"""AssistantGateway'in agent-service uygulaması: OpenAI uyumlu uç, kiracının portal sohbet anahtarı."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime
from uuid import UUID

import httpx

from hisar_core.errors import REQUEST_ID_HEADER, AppError
from hisar_core.log import request_id_var
from portal_api.domain.chat import (
    ActionResult,
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatFile,
    ChatMessage,
    ChatProgress,
    ChatSource,
    ChatStep,
    ChatUsage,
    NotFound,
    PendingActionInfo,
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
                headers=_headers(api_key),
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
            not_found=_not_found(meta),
            pending_action=_pending(meta),
            action=_action(meta),
            files=_files(meta),
            recorded=tuple(r for r in meta.get("recorded") or () if isinstance(r, dict)),
        )


    async def stream(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict,
                     system: str | None = None, temperature: float | None = None) -> AsyncIterator[ChatEvent]:
        """Gerçek akış: metin parçaları, araç adımları, sonda yetkili cevap (agent `metadata.answer`).
        Hata akış başlamadan HTTP durumuyla, akış ortasında hata parçasıyla gelir — ikisi de AppError."""
        body = _body(assistant, messages, metadata, system, temperature) | {
            "stream": True, "stream_options": {"include_usage": True}}
        request = self._http.build_request("POST", f"{self._url}/v1/chat/completions", json=body, timeout=self._timeout,
                                           headers=_headers(api_key))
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
                        raise _mapped(str(err.get("code", "")), str(err.get("message") or ""), err.get("details"),
                                      fallback=f"Akış kesildi ({err.get('code', '')})")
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
            usage=usage,
            not_found=_not_found(meta),
            pending_action=_pending(meta),
            action=_action(meta),
            files=_files(meta))


def _body(model: str, messages: list[ChatMessage], metadata: dict, system: str | None,
          temperature: float | None) -> dict:
    wire = [{"role": m.role, "content": m.content} for m in messages]
    body: dict = {"model": model, "messages": [{"role": "system", "content": system}, *wire] if system else wire,
                  "metadata": metadata}
    if temperature is not None:
        body["temperature"] = temperature
    return body


def _headers(api_key: str) -> dict[str, str]:
    """Kullanıcının gördüğü istek kimliği agent-service'e geçer: iki servisin logu ve koşu özeti aynı referansı
    taşır (ADR-031)."""
    headers = {"Authorization": f"Bearer {api_key}"}
    if rid := request_id_var.get():
        headers[REQUEST_ID_HEADER] = rid
    return headers


# Müşterinin bir şey yapabileceği hatalar kendi koduyla geçer (ADR-031); gerisi "asistan yanıt vermiyor"
_PASS = {
    "budget_exceeded": (429, "Kurumun aylık bütçesi doldu"),
    "content_blocked": (400, "İleti kurumun koruma kuralına takıldı"),
    "context_too_long": (400, "Konuşma ve dokümanlar modelin bağlam sınırını aşıyor"),
    "model_timeout": (504, "Model zamanında yanıt vermedi"),
    "internal_error": (502, "Asistan servisinde beklenmeyen hata"),
    "mcp_action_not_found": (404, "Onay bekleyen işlem bulunamadı"),
    "mcp_action_expired": (410, "İşlemin onay süresi doldu; asistandan yeniden iste"),
    "mcp_action_decided": (409, "Bu işlem için zaten karar verildi"),
}


def _mapped(code: str, message: str, details: object, fallback: str) -> AppError:
    if code in ("agent_busy", "quota_exceeded", "rate_limited"):
        return AppError("agent_busy" if code == "agent_busy" else "rate_limited", 429,
                        "Asistan şu an meşgul; biraz sonra tekrar dene")
    if code in _PASS:
        status, default = _PASS[code]
        rule = [{"field": "rule", "issue": str(d["issue"])} for d in details or []
                if isinstance(d, dict) and d.get("field") == "rule"
                and isinstance(d.get("issue"), str) and d["issue"].isalnum() and len(d["issue"]) <= 24] \
            if code == "content_blocked" and isinstance(details, list) else []
        # Koruma mesajı bizim (ADR-019): ham LiteLLM metni değil; diğerlerinde sabit metin
        text = (message[:200] or default) if code == "content_blocked" else default
        return AppError(code, status, text, rule[:1])
    return AppError(*_UNAVAILABLE, fallback)


def _raise_for(r: httpx.Response) -> None:
    code = _error_code(r)
    if r.status_code == 401:
        raise AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if r.status_code >= 400:
        try:
            err = r.json().get("error") or {}
        except ValueError:
            err = {}
        raise _mapped(code, str(err.get("message") or "") if isinstance(err, dict) else "",
                      err.get("details") if isinstance(err, dict) else None,
                      fallback=f"Asistan servisi HTTP {r.status_code} ({code})")


def _usage(raw: object) -> ChatUsage | None:
    if not isinstance(raw, dict):
        return None
    try:
        return ChatUsage(int(raw.get("prompt_tokens") or 0), int(raw.get("completion_tokens") or 0))
    except (TypeError, ValueError):
        return None



def _error_code(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", {}).get("code", ""))
    except ValueError:
        return ""


def _step(d: dict, tool: str) -> ChatStep:
    error = d.get("error")
    return ChatStep(tool, d.get("arguments") or {}, bool(d.get("ok")),
                    error if error in ("unreachable", "tool_error", "timeout", "failed", "rejected",
                                       "policy_denied") else None,
                    d.get("pending") is True,
                    " ".join(d["message"].split())[:300] if isinstance(d.get("message"), str) else None,
                    d["count"] if isinstance(d.get("count"), int) and not isinstance(d.get("count"), bool) else None,
                    d.get("empty") is True, d.get("dry_run") is True,
                    d["output"][:4000] if isinstance(d.get("output"), str) else None,
                    tuple(_step(c, str(c.get("tool", ""))) for c in d.get("steps") or () if isinstance(c, dict)))


def _files(meta: dict) -> tuple[ChatFile, ...]:
    out: list[ChatFile] = []
    for f in meta.get("files") or []:
        try:
            out.append(ChatFile(UUID(str(f["id"])), str(f["name"])[:255], int(f["size"]),
                                str(f.get("content_type") or "application/octet-stream")[:100]))
        except (KeyError, TypeError, ValueError):
            continue
    return tuple(out[:10])


def _pending(meta: dict) -> PendingActionInfo | None:
    raw = meta.get("pending_action")
    if not isinstance(raw, dict):
        return None
    try:
        return PendingActionInfo(UUID(str(raw["id"])), str(raw.get("connection") or "")[:120],
                                 str(raw.get("tool") or "")[:120],
                                 raw["arguments"] if isinstance(raw.get("arguments"), dict) else {},
                                 datetime.fromisoformat(str(raw["expires_at"])),
                                 tuple(str(v)[:80] for v in raw.get("via") or () if isinstance(v, str))[:3])
    except (KeyError, ValueError):
        return None


def _action(meta: dict) -> ActionResult | None:
    raw = meta.get("action")
    if not isinstance(raw, dict) or raw.get("status") not in ("approved", "rejected", "failed"):
        return None
    try:
        return ActionResult(UUID(str(raw["id"])), raw["status"])
    except (KeyError, ValueError):
        return None


def _not_found(meta: dict) -> NotFound | None:
    raw = meta.get("not_found")
    if not isinstance(raw, dict) or raw.get("reason") not in ("no_match", "no_collections"):
        return None
    names = raw.get("collections") if isinstance(raw.get("collections"), list) else []
    return NotFound(raw["reason"], tuple(str(n)[:120] for n in names[:20]))


def _steps(meta: dict) -> tuple[ChatStep, ...]:
    return tuple(_step(s, s["tool"]) for s in meta.get("steps", []))

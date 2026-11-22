"""agent-service istemcileri (HS 4c):
- `AgentServiceClient` (`AssistantGateway`): asistan koşusu harness `Runs` sözleşmesiyle (Agent Protocol,
  `langgraph_sdk`); son durum ve akış parçaları portalın sohbet tiplerine eşlenir.
- `ModelChatClient` (`ModelGateway`): düz model çağrısı OpenAI uyumlu uçla (playground, yargıç).
Anahtar kiracının portal sohbet ya da gömme anahtarıdır (ADR-009)."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime
from uuid import UUID

import httpx

from hisar_core.errors import REQUEST_ID_HEADER, AppError
from hisar_core.log import request_id_var
from hisar_core.org_token import org_token_headers
from modules.conversations.contract import (
    ActionResult,
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatFile,
    ChatMessage,
    ChatProgress,
    ChatQueued,
    ChatSource,
    ChatStatus,
    ChatStep,
    ChatUsage,
    NotFound,
    PendingActionInfo,
)
from modules.harness.contract import RunContext, Runs

_UNAVAILABLE = ("assistant_unavailable", 502)


class AgentServiceClient:
    def __init__(self, runs: Runs) -> None:
        self._runs = runs

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict) -> ChatAnswer:
        context, command = _context(metadata)
        try:
            out = await self._runs.wait(api_key, assistant, _wire(messages), context, command)
        except AppError as exc:
            raise _portal_error(exc) from None
        return _answer(out)

    async def stream(self, api_key: str, assistant: str, messages: list[ChatMessage],
                     metadata: dict) -> AsyncIterator[ChatEvent]:
        """Gerçek akış: metin parçaları, araç başladı (durum satırı) ve araç adımları, sonda yetkili cevap
        (`values`). Hata akış başlamadan `AppError`, akış ortasında `error` parçası — ikisi de `AppError`."""
        context, command = _context(metadata)
        final = None
        try:
            async for part in self._runs.stream(api_key, assistant, _wire(messages), context, command):
                if part.event == "messages":
                    chunk = part.data[0] if isinstance(part.data, list) and part.data else {}
                    if isinstance(chunk, dict) and chunk.get("content"):
                        yield ChatDelta(str(chunk["content"]))
                elif part.event == "custom" and isinstance(part.data, dict) and part.data.get("type") == "step":
                    yield ChatProgress(_step(part.data, str(part.data.get("tool", ""))))
                elif part.event == "custom" and isinstance(part.data, dict) and part.data.get("type") == "queued":
                    yield ChatQueued(int(part.data.get("position") or 1))
                elif part.event == "custom" and isinstance(part.data, dict) and part.data.get("type") == "step_started":
                    if isinstance(part.data.get("status"), str) and part.data["status"].strip():
                        yield ChatStatus(part.data["status"].strip())
                elif part.event == "values" and isinstance(part.data, dict):
                    final = part.data
                elif part.event == "error":
                    err = part.data if isinstance(part.data, dict) else {}
                    raise _mapped(str(err.get("error") or ""), str(err.get("message") or ""), err.get("details"),
                                  fallback=f"Akış kesildi ({err.get('error', '')})")
        except AppError as exc:
            raise _portal_error(exc) from None
        if final is None:
            raise AppError(*_UNAVAILABLE, "Akış son durum olmadan bitti")
        yield _answer(final)


def _context(metadata: dict) -> tuple[RunContext, dict | None]:
    """Portalın kurduğu bağlam; onay kartındaki karar LangGraph'ın devam komutu olur."""
    context = dict(metadata)
    action = context.pop("hisar_action", None)
    command = {"resume": {"action_id": action.get("id"), "decision": action.get("decision"),
                          **{k: action[k] for k in ("args", "message") if k in action}}} \
        if isinstance(action, dict) else None
    return context, command      # type: ignore[return-value]


def _wire(messages: list[ChatMessage]) -> list[dict]:
    return [{"role": m.role, "content": m.content} for m in messages]


def _answer(values: dict) -> ChatAnswer:
    meta = values.get("hisar") if isinstance(values.get("hisar"), dict) else {}
    last = (values.get("messages") or [{}])[-1]
    return ChatAnswer(
        answer=str(last.get("content") or "") if isinstance(last, dict) else "",
        sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                 s.get("page_from")) for s in meta.get("sources", [])),
        steps=_steps(meta),
        usage=_usage(values.get("usage")),
        not_found=_not_found(meta),
        pending_action=_pending(meta),
        action=_action(meta),
        files=_files(meta),
        recorded=tuple(r for r in meta.get("recorded") or () if isinstance(r, dict)),
        problems=_problems(meta),
        **_summary(meta),
    )


def _summary(meta: dict) -> dict:
    """AM2: harness'in yenilediği konuşma özeti (metadata.context.summary = {text, covered})."""
    context = meta.get("context") if isinstance(meta.get("context"), dict) else {}
    raw = context.get("summary") if isinstance(context.get("summary"), dict) else {}
    text, covered = raw.get("text"), raw.get("covered")
    if not isinstance(text, str) or not text.strip() or not isinstance(covered, int) or covered <= 0:
        return {}
    return {"summary": text, "summary_covered": covered}


def _problems(meta: dict) -> tuple[str, ...]:
    context = meta.get("context") if isinstance(meta.get("context"), dict) else {}
    raw = context.get("problems") if isinstance(context.get("problems"), list) else []
    return tuple(str(p)[:40] for p in raw[:50] if isinstance(p, str))


def _portal_error(exc: AppError) -> AppError:
    """agent-service kodu → portalın gösterdiği kod (müşterinin bir şey yapabileceği hatalar kendi koduyla)."""
    if exc.status == 401 or exc.code == "invalid_api_key":  # noqa: PLR2004 DZ2 taban (ADR-094)
        return AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if exc.code == "assistant_unavailable":
        return exc
    return _mapped(exc.code, exc.message, exc.details, fallback=f"Asistan servisi HTTP {exc.status} ({exc.code})")


class ModelChatClient:
    """Düz model: OpenAI uyumlu `/v1/chat/completions` (agent-service → LiteLLM). Yalnızca metin ve kullanım."""

    def __init__(self, http: httpx.AsyncClient, base_url: str, timeout_s: float) -> None:
        self._http, self._url, self._timeout = http, base_url.rstrip("/"), timeout_s

    async def ask(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
                  temperature: float | None = None) -> ChatAnswer:
        try:
            r = await self._http.post(f"{self._url}/v1/chat/completions", headers=await _headers(api_key),
                                      json=_body(model, messages, {}, system, temperature), timeout=self._timeout)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") from None
        _raise_for(r)
        body = r.json()
        return ChatAnswer(answer=body["choices"][0]["message"].get("content") or "", sources=(), steps=(),
                          usage=_usage(body.get("usage")))

    async def stream(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
                     temperature: float | None = None) -> AsyncIterator[ChatEvent]:
        body = _body(model, messages, {}, system, temperature) | {
            "stream": True, "stream_options": {"include_usage": True}}
        request = self._http.build_request("POST", f"{self._url}/v1/chat/completions", json=body, timeout=self._timeout,
                                           headers=await _headers(api_key))
        try:
            r = await self._http.send(request, stream=True)
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") from None
        text: list[str] = []
        usage = None
        try:
            if r.status_code != 200:  # noqa: PLR2004 DZ2 taban (ADR-094)
                await r.aread()
                _raise_for(r)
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
                    raise _mapped(str(err.get("code", "")), str(err.get("message") or ""), err.get("details"),
                                  fallback=f"Akış kesildi ({err.get('code', '')})")
                for choice in chunk.get("choices") or []:
                    if delta := (choice.get("delta") or {}).get("content"):
                        text.append(delta)
                        yield ChatDelta(delta)
                usage = _usage(chunk.get("usage")) or usage
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Akış kesildi: {type(exc).__name__}") from None
        finally:
            await r.aclose()
        yield ChatAnswer(answer="".join(text), sources=(), steps=(), usage=usage)


def _body(model: str, messages: list[ChatMessage], metadata: dict, system: str | None,
          temperature: float | None) -> dict:
    wire = [{"role": m.role, "content": m.content} for m in messages]
    body: dict = {"model": model, "messages": [{"role": "system", "content": system}, *wire] if system else wire,
                  "metadata": metadata}
    if temperature is not None:
        body["temperature"] = temperature
    return body


async def _headers(api_key: str) -> dict[str, str]:
    """Kullanıcının gördüğü istek kimliği agent-service'e geçer: iki servisin logu ve koşu özeti aynı referansı
    taşır (ADR-031)."""
    headers = {"Authorization": f"Bearer {api_key}", **(await org_token_headers())}     # SG F2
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
            if code == "content_blocked" and isinstance(details, list) else []  # noqa: PLR2004 DZ2 taban (ADR-094)
        # Koruma mesajı bizim (ADR-019): ham LiteLLM metni değil; diğerlerinde sabit metin
        text = (message[:200] or default) if code == "content_blocked" else default
        return AppError(code, status, text, rule[:1])
    return AppError(*_UNAVAILABLE, fallback)


def _raise_for(r: httpx.Response) -> None:
    code = _error_code(r)
    if r.status_code == 401:  # noqa: PLR2004 DZ2 taban (ADR-094)
        raise AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if r.status_code >= 400:  # noqa: PLR2004 DZ2 taban (ADR-094)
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
                                       "policy_denied", "auth_required") else None,
                    d.get("pending") is True,
                    " ".join(d["message"].split())[:300] if isinstance(d.get("message"), str) else None,
                    d["count"] if isinstance(d.get("count"), int) and not isinstance(d.get("count"), bool) else None,
                    d.get("empty") is True, d.get("dry_run") is True,
                    d["output"][:4000] if isinstance(d.get("output"), str) else None,
                    tuple(_step(c, str(c.get("tool", ""))) for c in d.get("steps") or () if isinstance(c, dict)),
                    d["link"][:40] if isinstance(d.get("link"), str) else None,
                    _ms(d.get("duration_ms")), _label(d.get("catalog")), _label(d.get("title")))


def _label(v: object) -> str | None:
    return (" ".join(v.split())[:120] or None) if isinstance(v, str) else None


def _ms(v: object) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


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
                                 tuple(str(v)[:80] for v in raw.get("via") or () if isinstance(v, str))[:3],
                                 _label(raw.get("catalog")), _label(raw.get("title")), raw.get("four_eyes") is True)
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

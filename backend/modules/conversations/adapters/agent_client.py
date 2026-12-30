"""agent-service istemcileri (HS 4c):
- `AgentServiceClient` (`AssistantGateway`): asistan koşusu harness `Runs` sözleşmesiyle (Agent Protocol,
  `langgraph_sdk`); son durum ve akış parçaları portalın sohbet tiplerine eşlenir.
- `AgentModelChatClient` (`ModelGateway`): düz model çağrısı OpenAI uyumlu uçla (playground, yargıç).
Anahtar kiracının portal sohbet ya da gömme anahtarıdır (ADR-009)."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from datetime import datetime
from http import HTTPStatus
from typing import Any
from uuid import UUID

import httpx

from hisar_core.errors import REQUEST_ID_HEADER, AppError, relay, write_outcome
from hisar_core.json_values import is_array, is_object
from hisar_core.log import request_id_var
from hisar_core.org_token import org_token_headers
from modules.conversations.contract import (
    ActionOutcome,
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
from modules.harness.contract import Command, RunContext, Runs

_UNAVAILABLE = ("assistant_unavailable", 502)
TITLES_MAX = 20                  # doküman adımında en çok ad


class AgentServiceClient:
    def __init__(self, runs: Runs) -> None:
        self._runs = runs

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage],
                  metadata: dict[str, Any]) -> ChatAnswer:
        context, command = _context(metadata)
        try:
            out = await self._runs.wait(api_key, assistant, _wire(messages), context, command)
        except AppError as exc:
            raise _portal_error(exc) from None
        return _answer(out)

    async def stream(self, api_key: str, assistant: str, messages: list[ChatMessage],
                     metadata: dict[str, Any]) -> AsyncIterator[ChatEvent]:
        """Gerçek akış: metin parçaları, araç başladı (durum satırı) ve araç adımları, sonda yetkili cevap
        (`values`). Hata akış başlamadan `AppError`, akış ortasında `error` parçası — ikisi de `AppError`."""
        context, command = _context(metadata)
        final: dict[str, Any] | None = None
        try:
            async for part in self._runs.stream(api_key, assistant, _wire(messages), context, command):
                # SDK alanı `data: dict` (öğe türü bilinmez; `messages-tuple` parçası liste gelir): NamedTuple'ın
                # `_asdict` değeri dış veri olarak okunur, biçim aşağıda daraltılır
                data: object = part._asdict()["data"]
                payload = _object(data)
                if part.event == "messages":
                    chunk: object = data[0] if is_array(data) and data else {}
                    if is_object(chunk) and chunk.get("content"):
                        yield ChatDelta(str(chunk["content"]))
                elif part.event == "custom" and payload is not None and payload.get("type") == "step":
                    yield ChatProgress(_step(payload, str(payload.get("tool", ""))))
                elif part.event == "custom" and payload is not None and payload.get("type") == "queued":
                    yield _queued(payload)
                elif part.event == "custom" and payload is not None and payload.get("type") == "step_started":
                    if isinstance(payload.get("status"), str) and payload["status"].strip():
                        yield ChatStatus(payload["status"].strip())
                elif part.event == "values" and payload is not None:
                    final = payload
                elif part.event == "error":       # akış ortası: yanıt 200 ile başlamıştı
                    err = _obj(data)
                    raise _mapped(HTTPStatus.OK, str(err.get("error") or ""), str(err.get("message") or ""),
                                  err.get("details"))
        except AppError as exc:
            raise _portal_error(exc) from None
        if final is None:
            raise AppError(*_UNAVAILABLE, "Akış son durum olmadan bitti")
        yield _answer(final)


def _context(metadata: dict[str, Any]) -> tuple[RunContext, Command | None]:
    """Portalın kurduğu bağlam; onay kartındaki karar LangGraph'ın devam komutu olur."""
    context = dict(metadata)
    action: object = context.pop("hisar_action", None)
    command: Command | None = None
    if is_object(action):
        command = {"resume": {"action_id": action.get("id"), "decision": action.get("decision"),
                              **{k: action[k] for k in ("args", "message") if k in action}}}
    return RunContext(**context), command


def _wire(messages: list[ChatMessage]) -> list[dict[str, Any]]:
    return [{"role": m.role, "content": m.content} for m in messages]


def _answer(values: Mapping[str, Any]) -> ChatAnswer:
    meta = _obj(values.get("hisar"))
    messages: list[Any] = values.get("messages") or [{}]
    last: object = messages[-1]
    return ChatAnswer(
        answer=str(last.get("content") or "") if is_object(last) else "",
        sources=tuple(ChatSource(s["n"], UUID(s["document_id"]), s["filename"], tuple(s["heading_path"]),
                                 s.get("page_from")) for s in meta.get("sources", [])),
        steps=_steps(meta),
        usage=_usage(values.get("usage")),
        not_found=_not_found(meta),
        pending_action=_pending(meta),
        action=_action(meta),
        files=_files(meta),
        recorded=tuple(r for r in meta.get("recorded") or () if is_object(r)),
        problems=_problems(meta),
        **_summary(meta),
    )


def _summary(meta: dict[str, Any]) -> dict[str, Any]:
    """AM2: harness'in yenilediği konuşma özeti (metadata.context.summary = {text, covered})."""
    raw = _obj(_obj(meta.get("context")).get("summary"))
    text: object = raw.get("text")
    covered: object = raw.get("covered")
    if not isinstance(text, str) or not text.strip() or not isinstance(covered, int) or covered <= 0:
        return {}
    return {"summary": text, "summary_covered": covered}


def _problems(meta: dict[str, Any]) -> tuple[str, ...]:
    raw = _arr(_obj(meta.get("context")).get("problems"))
    return tuple(str(p)[:40] for p in raw[:50] if isinstance(p, str))


def _queued(payload: dict[str, Any]) -> ChatQueued:
    """Konum 0 "sıra geldi"dir (CAK), alanın yokluğu 1 sayılır; `reason` yoksa asistan sırası."""
    position: object = payload.get("position")
    reason: object = payload.get("reason")
    return ChatQueued(position if isinstance(position, int) else 1, reason if isinstance(reason, str) else None)


def _object(value: object) -> dict[str, Any] | None:
    """Dış JSON nesnesi (koşu sonucu, akış parçası, model yanıtı): alanları dış veri (`Any`); nesne değilse None."""
    return value if is_object(value) else None


def _obj(value: object) -> dict[str, Any]:
    return value if is_object(value) else {}


def _arr(value: object) -> list[Any]:
    return value if is_array(value) else []


def _portal_error(exc: AppError) -> AppError:
    """agent-service kodu → portalın gösterdiği kod (müşterinin bir şey yapabileceği hatalar kendi koduyla)."""
    if exc.status == HTTPStatus.UNAUTHORIZED or exc.code == "invalid_api_key":
        return AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if exc.code == "assistant_unavailable" or _RELAYED.get(exc.code) == exc.status:     # zaten portal kodu
        return exc
    return _mapped(exc.status, exc.code, exc.message, exc.details)


class AgentModelChatClient:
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
        body: dict[str, Any] = r.json()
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
        usage: ChatUsage | None = None
        try:
            if r.status_code != HTTPStatus.OK:
                await r.aread()
                _raise_for(r)
            async for line in r.aiter_lines():
                line = line.strip()
                if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                    continue
                try:
                    chunk: dict[str, Any] = json.loads(line[5:])
                except ValueError:
                    continue
                if chunk.get("error"):        # akış ortası: yanıt 200 ile başlamıştı
                    err = _obj(chunk["error"])
                    raise _mapped(HTTPStatus.OK, str(err.get("code", "")), str(err.get("message") or ""),
                                  err.get("details"))
                choices: list[dict[str, Any]] = chunk.get("choices") or []
                for choice in choices:
                    change: dict[str, Any] = choice.get("delta") or {}
                    if delta := change.get("content"):
                        text.append(delta)
                        yield ChatDelta(delta)
                usage = _usage(chunk.get("usage")) or usage
        except httpx.HTTPError as exc:
            raise AppError(*_UNAVAILABLE, f"Akış kesildi: {type(exc).__name__}") from None
        finally:
            await r.aclose()
        yield ChatAnswer(answer="".join(text), sources=(), steps=(), usage=usage)


def _body(model: str, messages: list[ChatMessage], metadata: dict[str, Any], system: str | None,
          temperature: float | None) -> dict[str, Any]:
    wire = [{"role": m.role, "content": m.content} for m in messages]
    body: dict[str, Any] = {"model": model,
                            "messages": [{"role": "system", "content": system}, *wire] if system else wire,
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


# Müşterinin bir şey yapabileceği hatalar kendi koduyla geçer (ADR-031, ADR-095 aktarım kuralı); gerisi "asistan yanıt
# vermiyor". İletiler agent-service'in kendi metni (koruma iletisi bizim, ham LiteLLM metni değil; ADR-019).
# model_timeout yalnızca akış ortasında gelir: koşu başlamadan gelen 5xx her zaman assistant_unavailable.
_RELAYED = {"budget_exceeded": 429, "content_blocked": 400, "context_too_long": 400, "model_timeout": 504,
            "mcp_action_not_found": 404, "mcp_action_expired": 410, "mcp_action_decided": 409}
_BUSY = "Asistan şu an meşgul; biraz sonra tekrar dene"


def _mapped(status: int, code: str, message: str, details: object) -> AppError:
    if code == "agent_busy":
        return AppError("agent_busy", 429, _BUSY)
    if code in ("quota_exceeded", "rate_limited"):
        write = write_outcome(details)                      # kod değişse de yazmanın sonucu kalır (CY2 Y7)
        return AppError("rate_limited", 429, _BUSY, write, no_retry=bool(write))
    body = {"error": {"code": code, "message": message, "details": details}}
    return relay(status, body, "assistant_unavailable", _RELAYED)


def _raise_for(r: httpx.Response) -> None:
    if r.status_code == HTTPStatus.UNAUTHORIZED:
        raise AppError("invalid_api_key", 401, "Sohbet anahtarı geçersiz")
    if r.is_error:
        try:
            err: object = r.json().get("error") or {}
        except ValueError:
            err = {}
        fields = _obj(err)
        raise _mapped(r.status_code, _error_code(r), str(fields.get("message") or ""), fields.get("details"))


def _usage(raw: object) -> ChatUsage | None:
    fields = _object(raw)
    if fields is None:
        return None
    try:
        return ChatUsage(int(fields.get("prompt_tokens") or 0), int(fields.get("completion_tokens") or 0))
    except (TypeError, ValueError):
        return None


def _error_code(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", {}).get("code", ""))
    except ValueError:
        return ""


def _step(d: dict[str, Any], tool: str) -> ChatStep:
    error: object = d.get("error")
    return ChatStep(tool, d.get("arguments") or {}, bool(d.get("ok")),
                    error if error in ("unreachable", "tool_error", "timeout", "failed", "rejected",
                                       "policy_denied", "auth_required") else None,
                    d.get("pending") is True,
                    " ".join(d["message"].split())[:300] if isinstance(d.get("message"), str) else None,
                    d["count"] if isinstance(d.get("count"), int) and not isinstance(d.get("count"), bool) else None,
                    d.get("empty") is True, d.get("dry_run") is True,
                    d["output"][:4000] if isinstance(d.get("output"), str) else None,
                    tuple(_step(c, str(c.get("tool", ""))) for c in d.get("steps") or () if is_object(c)),
                    d["link"][:40] if isinstance(d.get("link"), str) else None,
                    _ms(d.get("duration_ms")), _label(d.get("catalog")), _label(d.get("title")),
                    _titles(d.get("found_titles")))


def _titles(v: object) -> tuple[str, ...] | None:
    """Doküman adımının bulduğu adlar; metinden ayrıştırılmaz, alan yoksa None."""
    return tuple(t for x in v[:TITLES_MAX] if (t := _label(x))) if is_array(v) else None


def _label(v: object) -> str | None:
    return (" ".join(v.split())[:120] or None) if isinstance(v, str) else None


def _ms(v: object) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _files(meta: dict[str, Any]) -> tuple[ChatFile, ...]:
    out: list[ChatFile] = []
    files: list[Any] = meta.get("files") or []
    for f in files:
        try:
            out.append(ChatFile(UUID(str(f["id"])), str(f["name"])[:255], int(f["size"]),
                                str(f.get("content_type") or "application/octet-stream")[:100]))
        except (KeyError, TypeError, ValueError):
            continue
    return tuple(out[:10])


def _pending(meta: dict[str, Any]) -> PendingActionInfo | None:
    raw = _object(meta.get("pending_action"))
    if raw is None:
        return None
    try:
        return PendingActionInfo(UUID(str(raw["id"])), str(raw.get("connection") or "")[:120],
                                 str(raw.get("tool") or "")[:120],
                                 raw["arguments"] if is_object(raw.get("arguments")) else {},
                                 datetime.fromisoformat(str(raw["expires_at"])),
                                 tuple(str(v)[:80] for v in raw.get("via") or () if isinstance(v, str))[:3],
                                 _label(raw.get("catalog")), _label(raw.get("title")), raw.get("four_eyes") is True,
                                 raw.get("outcome_unknown_before") is True)
    except (KeyError, ValueError):
        return None


def _action(meta: dict[str, Any]) -> ActionResult | None:
    raw = _object(meta.get("action"))
    if raw is None or raw.get("status") not in ("approved", "rejected", "failed"):
        return None
    try:
        return ActionResult(UUID(str(raw["id"])), ActionOutcome(raw["status"]))
    except (KeyError, ValueError):
        return None


def _not_found(meta: dict[str, Any]) -> NotFound | None:
    raw = _object(meta.get("not_found"))
    if raw is None or raw.get("reason") not in ("no_match", "no_collections"):
        return None
    names = _arr(raw.get("collections"))
    return NotFound(raw["reason"], tuple(str(n)[:120] for n in names[:20]))


def _steps(meta: dict[str, Any]) -> tuple[ChatStep, ...]:
    steps: list[dict[str, Any]] = meta.get("steps", [])
    return tuple(_step(s, s["tool"]) for s in steps)

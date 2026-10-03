"""Ajan döngüsü (docs/07): LangGraph durum grafiği — model ⇄ araçlar, tur sınırlı.

Model çağrısı ModelGateway ile, müşterinin anahtarıyla (ADR-009). LangGraph yalnızca akışı
tutar; LangChain model sarmalayıcısı kullanılmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import TypedDict

from langgraph.graph import END, StateGraph

from agent_service.domain.agent import AgentResult, Step, conversation, requested_collections
from agent_service.domain.assistant import (ASSISTANT_PREFIX, BUILTIN_ASSISTANTS, GROUNDED_WITHOUT_SOURCES,
                                            NO_COLLECTIONS_ANSWER, NOT_FOUND_ANSWER, AssistantDefinition)
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.ports import DocumentLibrary, DocumentSearch, ModelGateway, TenantLimits
from agent_service.services.toolbox import Toolbox, ToolError
from hisar_core.errors import AppError
from hisar_core.limits import Limit

log = logging.getLogger("hisar.agent")


class ConcurrencyGate:
    """Kiracı başına eşzamanlı ajan (agent_concurrency). Süreç içi: tek örnek varsayımı (docs/07)."""

    def __init__(self) -> None:
        self._active: dict[uuid.UUID, int] = defaultdict(int)

    def try_enter(self, tenant_id: uuid.UUID, limit: int) -> bool:
        if self._active[tenant_id] >= limit:
            return False
        self._active[tenant_id] += 1
        return True

    def leave(self, tenant_id: uuid.UUID) -> None:
        self._active[tenant_id] = max(0, self._active[tenant_id] - 1)


class _State(TypedDict):
    messages: list[dict]
    turns: int
    answer: str | None


class AgentRunner:
    def __init__(self, models: ModelGateway, limits: TenantLimits, search: DocumentSearch,
                 library: DocumentLibrary, gate: ConcurrencyGate) -> None:
        self._models, self._limits, self._search, self._library, self._gate = models, limits, search, library, gate

    async def handle(self, caller: CallerKey, body: dict) -> ChatOutcome:
        """ChatService'e `assistant:` önekiyle kayıtlı işleyici."""
        slug = str(body.get("model", ""))[len(ASSISTANT_PREFIX):]
        assistant = BUILTIN_ASSISTANTS.get(slug)
        if assistant is None:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        messages = conversation(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")

        tenant = caller.tenant_id
        if not self._gate.try_enter(tenant, await self._limits.get(tenant, Limit.AGENT_CONCURRENCY)):
            raise AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu; biraz sonra tekrar dene")
        try:
            result = await self.run(caller, assistant, messages, requested_collections(body), body.get("max_tokens"))
        finally:
            self._gate.leave(tenant)
        completion = _completion(f"{ASSISTANT_PREFIX}{assistant.slug}", result)
        return Stream(_as_sse(completion)) if body.get("stream") else Completion(completion)

    async def run(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                  requested: tuple[uuid.UUID, ...] | None, max_tokens: int | None) -> AgentResult:
        tenant = caller.tenant_id
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        collections = await self._library.visible_collections(tenant, caller.user_groups, requested)
        toolbox = Toolbox(caller, assistant.tools, collections, self._search, self._library)
        result = AgentResult(answer="")

        async def call_model(state: _State, with_tools: bool) -> dict:
            body: dict = {"model": assistant.model, "temperature": assistant.temperature,
                          "messages": [{"role": "system", "content": assistant.system_prompt}, *state["messages"]]}
            if max_tokens:
                body["max_tokens"] = max_tokens
            if with_tools:
                body["tools"] = toolbox.schemas()
            response = await self._models.complete(caller, body)
            for k, v in (response.get("usage") or {}).items():
                if k in result.usage and isinstance(v, int):
                    result.usage[k] += v
            return response["choices"][0]["message"]

        async def model_node(state: _State) -> dict:
            message = await call_model(state, with_tools=state["turns"] < max_turns)
            if message.get("tool_calls") and state["turns"] < max_turns:
                return {"messages": [*state["messages"], _assistant_message(message)]}
            return {"answer": message.get("content") or ""}

        async def tools_node(state: _State) -> dict:
            calls = state["messages"][-1].get("tool_calls") or []
            replies = []
            for call in calls:
                name = call.get("function", {}).get("name", "")
                args = _arguments(call.get("function", {}).get("arguments"))
                try:
                    output = await asyncio.wait_for(toolbox.run(name, args), timeout=timeout_s)
                    ok = True
                except ToolError as exc:
                    output, ok = f"Araç başarısız: {exc}", False
                except TimeoutError:
                    output, ok = f"Araç başarısız: {timeout_s} sn içinde yanıt vermedi", False
                except AppError as exc:                    # alt servis (rag) hatası: döngü sürer
                    output, ok = f"Araç başarısız: {exc.message}", False
                result.steps.append(Step(name, _public_args(args), ok))
                # Araç adı ve sonucu loglanır, içerik ve girdi loglanmaz (kural 4)
                log.info("agent.tool", extra={"tool": name, "ok": ok})
                replies.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
            return {"messages": [*state["messages"], *replies], "turns": state["turns"] + 1}

        def route(state: _State) -> str:
            return "end" if state.get("answer") is not None else "tools"

        if assistant.prefetch_search and "search_documents" in assistant.tools:
            messages = await self._prefetch(toolbox, result, messages, timeout_s)

        graph = StateGraph(_State)
        graph.add_node("model", model_node)
        graph.add_node("tools", tools_node)
        graph.set_entry_point("model")
        graph.add_conditional_edges("model", route, {"tools": "tools", "end": END})
        graph.add_edge("tools", "model")
        final = await graph.compile().ainvoke({"messages": messages, "turns": 0, "answer": None},
                                              config={"recursion_limit": 2 * max_turns + 4})
        result.answer = final["answer"] or ""
        result.sources = toolbox.sources
        if assistant.require_sources and not result.sources and not any(
                step.ok and step.tool in GROUNDED_WITHOUT_SOURCES for step in result.steps):
            # Dayanak yok: modelin metni (genel bilgiden uydurma olabilir) kullanıcıya gitmez
            result.answer = NOT_FOUND_ANSWER if collections else NO_COLLECTIONS_ANSWER
            log.info("agent.ungrounded_answer_replaced", extra={"collections": len(collections)})
        return result


    @staticmethod
    async def _prefetch(toolbox: Toolbox, result: AgentResult, messages: list[dict], timeout_s: int) -> list[dict]:
        """İlk aramayı ajan yapar; model sonucu bir araç çağrısı gibi görür (yeniden arama yapabilir)."""
        args = {"query": messages[-1]["content"][:500]}
        try:
            output, ok = await asyncio.wait_for(toolbox.run("search_documents", args), timeout=timeout_s), True
        except (ToolError, AppError, TimeoutError) as exc:
            output, ok = f"Araç başarısız: {getattr(exc, 'message', None) or exc or 'zaman aşımı'}", False
        result.steps.append(Step("search_documents", _public_args(args), ok))
        log.info("agent.tool", extra={"tool": "search_documents", "ok": ok, "prefetch": True})
        call_id = "prefetch-search"
        return [*messages,
                {"role": "assistant", "content": "", "tool_calls": [{"id": call_id, "type": "function", "function": {
                    "name": "search_documents", "arguments": json.dumps(args, ensure_ascii=False)}}]},
                {"role": "tool", "tool_call_id": call_id, "content": output}]


def _assistant_message(message: dict) -> dict:
    return {"role": "assistant", "content": message.get("content") or "", "tool_calls": message["tool_calls"]}


def _arguments(raw: object) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw) if isinstance(raw, str) else {}
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _public_args(args: dict) -> dict:
    """Yanıttaki adım özeti: kısa, yalnızca bilinen alanlar."""
    keep = ("query", "document_id", "page_from", "page_to", "expression", "top_k")
    return {k: (v[:200] if isinstance(v, str) else v) for k, v in args.items() if k in keep}


def _completion(model: str, result: AgentResult) -> dict:
    return {
        "id": f"chatcmpl-hisar-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": result.answer},
                     "finish_reason": "stop"}],
        "usage": result.usage,
        "metadata": {
            "sources": [{"n": s.n, "document_id": str(s.document_id), "filename": s.filename,
                         "heading_path": list(s.heading_path), "page_from": s.page_from} for s in result.sources],
            "steps": [{"tool": s.tool, "arguments": s.arguments, "ok": s.ok} for s in result.steps],
        },
    }


async def _as_sse(completion: dict) -> AsyncIterator[bytes]:
    base = {k: completion[k] for k in ("id", "created", "model")} | {"object": "chat.completion.chunk"}
    content = completion["choices"][0]["message"]["content"]
    for delta, finish in (({"role": "assistant", "content": content}, None), ({}, "stop")):
        chunk = base | {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        if finish:
            chunk |= {"usage": completion["usage"], "metadata": completion["metadata"]}
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode()
    yield b"data: [DONE]\n\n"

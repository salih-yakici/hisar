"""Ajan döngüsü (docs/07): LangGraph durum grafiği — model ⇄ araçlar, tur sınırlı.

Model çağrısı ModelGateway ile, müşterinin anahtarıyla (ADR-009). LangGraph yalnızca akışı
tutar; LangChain model sarmalayıcısı kullanılmaz.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from typing import TypedDict

from langgraph.graph import END, StateGraph

from agent_service.domain.agent import AgentResult, Step, conversation, requested_collections
from agent_service.domain.assistant import (
    ASSISTANT_PREFIX,
    BUILTIN_ASSISTANTS,
    GROUNDED_WITHOUT_SOURCES,
    NO_COLLECTIONS_ANSWER,
    NOT_FOUND_ANSWER,
    AssistantDefinition,
)
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.domain.citations import repair_citations
from agent_service.domain.streaming import ChunkAccumulator
from agent_service.ports import (
    AssistantStore,
    DocumentLibrary,
    DocumentSearch,
    McpDirectory,
    McpTools,
    ModelGateway,
    TenantLimits,
)
from agent_service.services.toolbox import McpBinding, Toolbox, ToolError
from hisar_core.assistants import DRAFT_SLUG, Definition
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
                 library: DocumentLibrary, gate: ConcurrencyGate, store: AssistantStore,
                 skills: dict | None = None, mcp_directory: McpDirectory | None = None,
                 mcp_tools: McpTools | None = None, streaming: bool = True,
                 model_name: Callable[[str], str] = str) -> None:
        """`model_name`: asistan tanımındaki rol (strong, medium) → LiteLLM'deki model adı (models.toml, kural 3)."""
        self._models, self._limits, self._search, self._library, self._gate = models, limits, search, library, gate
        self._model_name = model_name
        self._store, self._skills = store, skills or {}
        self._mcp_directory, self._mcp_tools = mcp_directory, mcp_tools
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)

    async def handle(self, caller: CallerKey, body: dict) -> ChatOutcome:
        """ChatService'e `assistant:` önekiyle kayıtlı işleyici."""
        slug = str(body.get("model", ""))[len(ASSISTANT_PREFIX):]
        messages = conversation(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")

        assistant, caller, collections = await self._resolve(caller, slug, body)
        tenant = caller.tenant_id
        if not self._gate.try_enter(tenant, await self._limits.get(tenant, Limit.AGENT_CONCURRENCY)):
            raise AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu; biraz sonra tekrar dene")
        if body.get("stream") and self._streaming and assistant.stream:
            # Gerçek akış: eşzamanlılık kapısı akış bitince bırakılır (_stream_events finally)
            return Stream(self._stream_events(caller, assistant, messages, collections, body.get("max_tokens")))
        try:
            result = await self.run(caller, assistant, messages, collections, body.get("max_tokens"))
        finally:
            self._gate.leave(tenant)
        completion = _completion(f"{ASSISTANT_PREFIX}{assistant.slug}", result)
        return Stream(_as_sse(completion)) if body.get("stream") else Completion(completion)

    async def _resolve(self, caller: CallerKey, slug: str, body: dict
                       ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Asistan + çağıranın bu çalıştırmadaki erişimi (docs/03 › Asistan isteği):
        - yerleşik doküman asistanı: çağıranın grupları, istekteki koleksiyonlar
        - taslak: yalnızca portal sohbet anahtarı; portal kullanıcısının gruplarıyla
        - kiracının asistanı: bağlı koleksiyonlar. Portal sohbetinde kullanıcının gruplarıyla kesişir;
          API anahtarında bağlama yetkidir — bağlı koleksiyonların grupları çağırana verilir."""
        tenant, requested = caller.tenant_id, requested_collections(body)
        builtin = BUILTIN_ASSISTANTS.get(slug)
        if builtin is not None:
            return builtin, caller, await self._library.visible_collections(tenant, caller.user_groups, requested)
        if slug == DRAFT_SLUG:
            if not caller.is_portal_chat:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            draft = (body.get("metadata") or {}).get("draft") if isinstance(body.get("metadata"), dict) else None
            if not isinstance(draft, dict) or not isinstance(draft.get("definition"), dict):
                raise AppError("validation_error", 422, "Taslak tanımı eksik")
            try:
                definition = Definition.from_dict(draft["definition"]).validated(
                    await self._limits.get(tenant, Limit.TOOLS_PER_ASSISTANT), frozenset(self._skills))
            except (TypeError, ValueError):
                raise AppError("validation_error", 422, "Taslak tanımı geçersiz") from None
            bound = requested_collections({"metadata": {"collection_ids": draft.get("collection_ids") or []}}) or ()
            assistant = AssistantDefinition.from_definition(DRAFT_SLUG, "Taslak", definition, self._skills)
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        stored = await self._store.get(tenant, slug)
        if stored is None:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        assistant = AssistantDefinition.from_definition(stored.slug, stored.name, stored.definition, self._skills)
        bound = tuple(c for c in stored.collection_ids if requested is None or c in requested)
        if caller.narrows_by_groups:
            return assistant, caller, await self._library.visible_collections(tenant, caller.user_groups, bound)
        granted, groups = await self._library.collection_grants(tenant, bound)
        return assistant, replace(caller, user_groups=tuple(dict.fromkeys((*caller.user_groups, *groups)))), granted

    async def _stream_events(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                             collections: tuple[uuid.UUID, ...], max_tokens: int | None) -> AsyncIterator[bytes]:
        """OpenAI uyumlu akış: metin parçaları `delta.content`; araç adımları `hisar` uzantısında; son parçada
        `metadata` (kaynaklar, adımlar ve **yetkili cevap** `answer` — atıf onarımı/kaynak koruması sonrası)."""
        queue: asyncio.Queue = asyncio.Queue()
        model = f"{ASSISTANT_PREFIX}{assistant.slug}"
        base = {"id": f"chatcmpl-hisar-{uuid.uuid4().hex}", "object": "chat.completion.chunk",
                "created": int(time.time()), "model": model}

        async def work() -> None:
            try:
                await queue.put(("done", await self.run(caller, assistant, messages, collections, max_tokens,
                                                        sink=queue.put)))
            except Exception as exc:  # noqa: BLE001 — istemciye hata parçası olarak gider
                await queue.put(("error", exc))

        def sse(payload: dict) -> bytes:
            return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()

        task = asyncio.create_task(work())
        try:
            yield sse(base | {"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]})
            while True:
                item = await queue.get()
                if isinstance(item, tuple):
                    kind, value = item
                    if kind == "done":
                        final = _completion(model, value)
                        yield sse(base | {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                                          "usage": final["usage"],
                                          "metadata": final["metadata"] | {"answer": value.answer}})
                    else:
                        code, message = (value.code, value.message) if isinstance(value, AppError) else \
                            ("internal_error", "Beklenmeyen hata")
                        if not isinstance(value, AppError):
                            log.exception("agent.stream_failed", exc_info=value)
                        yield sse({"error": {"code": code, "message": message}})
                    break
                if item["type"] == "delta":
                    delta = {"content": item["text"]}
                    yield sse(base | {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]})
                else:
                    yield sse(base | {"choices": [{"index": 0, "delta": {}, "finish_reason": None}], "hisar": item})
            yield b"data: [DONE]\n\n"
        finally:
            if not task.done():
                task.cancel()                            # istemci koptu: model turu yarıda bırakılır
            self._gate.leave(caller.tenant_id)

    async def run(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, sink=None) -> AgentResult:
        tenant = caller.tenant_id
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        mcp = await self._mcp_bindings(caller, assistant)
        toolbox = Toolbox(caller, assistant.tools, collections, self._search, self._library, mcp, self._mcp_tools)
        result = AgentResult(answer="")
        system_prompt = assistant.system_prompt + _mcp_guidance(mcp)

        async def call_model(state: _State, with_tools: bool) -> dict:
            body: dict = {"model": self._model_name(assistant.model), "temperature": assistant.temperature,
                          "messages": [{"role": "system", "content": system_prompt}, *state["messages"]]}
            if max_tokens:
                body["max_tokens"] = max_tokens
            # Kullanım analitiği (ADR-018): kiracıya özgü etiket — portal yalnızca kendi etiketlerini sorgular
            body["metadata"] = {"tags": [f"t:{tenant}:assistant:{assistant.slug}"]}
            if with_tools:
                body["tools"] = toolbox.schemas()
            if sink is None:
                response = await self._models.complete(caller, body)
                usage, message = response.get("usage") or {}, response["choices"][0]["message"]
            else:
                acc = ChunkAccumulator()
                async for chunk in await self._models.stream_chat(caller, body):
                    text = acc.feed(chunk)
                    # Kaynak koruması devreye girecekse (dayanak yok) metin akıtılmaz: yerine sabit cevap gelir
                    if text and grounded():
                        await sink({"type": "delta", "text": text})
                usage, message = acc.usage, acc.message()
            for k, v in usage.items():
                if k in result.usage and isinstance(v, int):
                    result.usage[k] += v
            return message

        def grounded() -> bool:
            return not assistant.require_sources or bool(toolbox.sources) or any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith("mcp:"))
                for step in result.steps)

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
                step = toolbox.step_name(name)
                result.steps.append(Step(step, _public_args(args), ok))
                if sink is not None:
                    await sink({"type": "step", "tool": step, "ok": ok, "arguments": _public_args(args)})
                # Araç adı ve sonucu loglanır, içerik ve girdi loglanmaz (kural 4)
                log.info("agent.tool", extra={"tool": step if not step.startswith("mcp:") else "mcp", "ok": ok})
                replies.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
            return {"messages": [*state["messages"], *replies], "turns": state["turns"] + 1}

        def route(state: _State) -> str:
            return "end" if state.get("answer") is not None else "tools"

        if assistant.prefetch_search and "search_documents" in assistant.tools:
            messages = await self._prefetch(toolbox, result, messages, timeout_s)
            if sink is not None:
                last = result.steps[-1]
                await sink({"type": "step", "tool": last.tool, "ok": last.ok, "arguments": last.arguments})

        graph = StateGraph(_State)
        graph.add_node("model", model_node)
        graph.add_node("tools", tools_node)
        graph.set_entry_point("model")
        graph.add_conditional_edges("model", route, {"tools": "tools", "end": END})
        graph.add_edge("tools", "model")
        final = await graph.compile().ainvoke({"messages": messages, "turns": 0, "answer": None},
                                              config={"recursion_limit": 2 * max_turns + 4})
        result.sources = toolbox.sources
        result.answer = repair_citations(final["answer"] or "", result.sources)
        if assistant.require_sources and not result.sources and not any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith("mcp:"))
                for step in result.steps):
            # Dayanak yok: modelin metni (genel bilgiden uydurma olabilir) kullanıcıya gitmez
            result.answer = NOT_FOUND_ANSWER if collections else NO_COLLECTIONS_ANSWER
            log.info("agent.ungrounded_answer_replaced", extra={"collections": len(collections)})
        return result


    async def _mcp_bindings(self, caller: CallerKey, assistant: AssistantDefinition) -> dict[str, McpBinding]:
        """Asistanın onaylı bağlantılarındaki, takıma açılmış (salt okunur) araçlar. Bağlı sisteme ulaşılamazsa
        asistan araçsız sürer — cevap yine dokümanlardan (ADR-021)."""
        if not assistant.mcp or self._mcp_directory is None or self._mcp_tools is None:
            return {}
        servers = await self._mcp_directory.approved(caller.tenant_id, assistant.mcp)
        if not servers:
            return {}
        try:
            specs = await self._mcp_tools.list_tools(caller)
        except AppError:
            log.warning("agent.mcp_unavailable", extra={"servers": len(servers)})
            return {}
        cap = await self._limits.get(caller.tenant_id, Limit.MCP_TOOLS_PER_ASSISTANT)
        out: dict[str, McpBinding] = {}
        for spec in specs:
            server = next((s for s in servers if spec.name.startswith(f"{s.server_name}-")), None)
            if server is None or len(out) >= cap:
                continue
            tool = spec.name[len(server.server_name) + 1:]
            short = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server.slug}__{tool}")[:64]
            out[short] = McpBinding(spec.name, server.name, tool, spec.description, spec.input_schema)
        return out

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


def _mcp_guidance(mcp: dict[str, McpBinding]) -> str:
    if not mcp:
        return ""
    names = ", ".join(dict.fromkeys(b.connection for b in mcp.values()))
    return (f"\n\nBağlı sistemler (canlı veri): {names}. Bu sistemlerdeki bilgiyle ilgili sorularda ilgili aracı "
            "kullan ve cevabın hangi sistemden geldiğini belirt. Araç sonucunda olmayan bilgiyi uydurma.")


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

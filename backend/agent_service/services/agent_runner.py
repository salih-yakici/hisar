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
from datetime import UTC, datetime, timedelta
from typing import TypedDict

from langgraph.graph import END, StateGraph

from agent_service.domain.agent import (
    ActionDecision,
    AgentResult,
    ProposedAction,
    Step,
    conversation,
    requested_collections,
)
from agent_service.domain.assistant import (
    ASSISTANT_PREFIX,
    BUILTIN_ASSISTANTS,
    GENERAL_ASSISTANT,
    GROUNDED_WITHOUT_SOURCES,
    NO_COLLECTIONS_ANSWER,
    NOT_FOUND_ANSWER,
    AssistantDefinition,
    general_assistant,
)
from agent_service.domain.attachments import Attachment, attachment_message, read_attachments
from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.domain.citations import repair_citations
from agent_service.domain.context import (
    CHARS_PER_TOKEN,
    compact_tool_results,
    estimate_tokens,
    fit_history,
    input_budget,
    message_tokens,
    total_tokens,
)
from agent_service.domain.run_record import CHANNELS, RunRecord, ToolCall, classify
from agent_service.domain.streaming import ChunkAccumulator
from agent_service.ports import (
    AssistantStore,
    DocumentLibrary,
    DocumentSearch,
    McpDirectory,
    McpTools,
    ModelGateway,
    PendingActions,
    RunLog,
    TenantLimits,
)
from agent_service.services.toolbox import McpBinding, Toolbox, ToolError
from hisar_core import metrics
from hisar_core.assistants import DRAFT_SLUG, Definition
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from hisar_core.log import request_id_var

log = logging.getLogger("hisar.agent")
_CONTEXT_TOO_LONG = ("context_too_long", 400,
                     "Soru ve gereken bağlam modelin sınırını aşıyor; yeni bir sohbet başlat ya da soruyu kısalt")
ATTACHMENT_TOOL_RESERVE = 4000      # ekli dosya varken doküman araması çıktısına bırakılan pay (token)
MCP_SCHEMA_SHARE = 0.5              # bağlı sistem araç şemalarına ayrılan en çok pay (girdi bütçesinin)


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
                 model_name: Callable[[str], str] = str, run_log: RunLog | None = None,
                 model_context: Callable[[str], int] = lambda role: 16384,
                 pending: PendingActions | None = None) -> None:
        """`model_context`: rol → modelin bağlamı (token, models.toml `context`; ADR-032 bağlam bütçesi)."""
        """`model_name`: asistan tanımındaki rol (strong, medium) → LiteLLM'deki model adı (models.toml, kural 3)."""
        self._models, self._limits, self._search, self._library, self._gate = models, limits, search, library, gate
        self._model_name = model_name
        self._store, self._skills = store, skills or {}
        self._mcp_directory, self._mcp_tools = mcp_directory, mcp_tools
        self._streaming = streaming          # platform anahtarı (CHAT_STREAMING)
        self._run_log = run_log              # koşu özeti (ADR-031); yoksa kaydedilmez
        self._model_context = model_context
        self._pending = pending              # onaylı yazma (ADR-040); yoksa yazma araçları verilmez

    async def handle(self, caller: CallerKey, body: dict) -> ChatOutcome:
        """ChatService'e `assistant:` önekiyle kayıtlı işleyici."""
        slug = str(body.get("model", ""))[len(ASSISTANT_PREFIX):]
        messages = conversation(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")

        assistant, caller, collections = await self._resolve(caller, slug, body)
        # Ekli dosyalar (ADR-038) yalnızca portal sohbetinden; API / gömme anahtarında yok sayılır
        attachments = read_attachments(body) if caller.is_portal_chat else []
        tenant = caller.tenant_id
        started, channel = _now(), _channel(caller, body)
        # Onaylı yazma (ADR-040) yalnızca portal sohbetinde, kayıtlı asistanda, kimliği bilinen kullanıcıyla:
        # API / gömme / değerlendirme / taslakta onay verecek doğrulanmış kişi yok → yazma aracı hiç verilmez
        allow_write = (channel == "portal" and caller.user is not None and assistant.mcp_write
                       and assistant.slug != DRAFT_SLUG and self._pending is not None)
        action = _action(body) if caller.is_portal_chat else None
        if action is not None and not allow_write:
            raise AppError("mcp_action_not_found", 404, "Onay bekleyen işlem bulunamadı")
        if not self._gate.try_enter(tenant, await self._limits.get(tenant, Limit.AGENT_CONCURRENCY)):
            exc = AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu; biraz sonra tekrar dene")
            await self._record(caller, assistant, channel, started, None, exc)
            raise exc
        if body.get("stream") and self._streaming and assistant.stream:
            # Gerçek akış: eşzamanlılık kapısı akış bitince bırakılır (_stream_events finally)
            return Stream(self._stream_events(caller, assistant, messages, collections, body.get("max_tokens"),
                                              channel, started, attachments, allow_write, action))
        try:
            result = await self.run(caller, assistant, messages, collections, body.get("max_tokens"),
                                    attachments=attachments, allow_write=allow_write, action=action)
        except Exception as exc:
            await self._record(caller, assistant, channel, started, None, exc)
            raise
        finally:
            self._gate.leave(tenant)
        await self._record(caller, assistant, channel, started, result, None)
        completion = _completion(f"{ASSISTANT_PREFIX}{assistant.slug}", result)
        return Stream(_as_sse(completion)) if body.get("stream") else Completion(completion)

    async def _resolve(self, caller: CallerKey, slug: str, body: dict
                       ) -> tuple[AssistantDefinition, CallerKey, tuple[uuid.UUID, ...]]:
        """Asistan + çağıranın bu çalıştırmadaki erişimi (docs/03 › Asistan isteği):
        - genel asistan: koleksiyon yok; kurum kapattıysa 403 (ADR-037)
        - yerleşik doküman asistanı: çağıranın grupları, istekteki koleksiyonlar
        - taslak: yalnızca portal sohbet anahtarı; portal kullanıcısının gruplarıyla
        - kiracının asistanı: bağlı koleksiyonlar. Portal sohbetinde kullanıcının gruplarıyla kesişir;
          API anahtarında bağlama yetkidir — bağlı koleksiyonların grupları çağırana verilir."""
        tenant, requested = caller.tenant_id, requested_collections(body)
        if slug == GENERAL_ASSISTANT.slug:
            # Genel asistan (ADR-037): dokümansız, koleksiyon yok. Gömülü pencere asistana bağlıdır, burada yok.
            if caller.is_embed:
                raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
            enabled, instructions = await self._store.general(tenant)
            if not enabled:
                raise AppError("general_assistant_disabled", 403, "Genel asistan kurumunda kapalı")
            return general_assistant(instructions), caller, ()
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

    async def _record(self, caller: CallerKey, assistant: AssistantDefinition, channel: str, started: float,
                      result: AgentResult | None, exc: BaseException | None) -> None:
        """Koşu özeti (ADR-031): içeriksiz. Taslak (deneme) kaydedilmez. Yazılamazsa cevap etkilenmez."""
        if assistant.slug == DRAFT_SLUG:
            return
        steps = result.steps if result is not None else []
        code = category = rule = None
        if exc is not None:
            code, category, rule = classify(exc)
        outcome = "error" if exc is not None else ("not_found" if result and result.not_found else "answered")
        usage = result.usage if result is not None else {}
        rid = request_id_var.get()
        record = RunRecord(
            assistant.slug, channel, _wall(started), int((time.monotonic() - started) * 1000), outcome,
            code, category, rule if rule and re.fullmatch(r"[A-Za-z0-9_]{1,24}", rule) else None,
            tuple(ToolCall(s.tool, s.ok, s.error) for s in steps),
            rid if rid and re.fullmatch(r"[0-9a-f]{32}", rid) else None,
            int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0),
            result.context_tokens if result else 0, result.history_dropped if result else 0)
        metrics.observe_assistant_run(record.outcome, record.error_category, record.channel,
                                      record.duration_ms / 1000)
        if self._run_log is None:
            return
        try:
            await self._run_log.record(caller.tenant_id, record)
        except Exception as err:  # noqa: BLE001 — özet yazılamadı diye müşteriye hata dönmez
            log.warning("agent.run_record_failed", extra={"error": type(err).__name__})

    async def _stream_events(self, caller: CallerKey, assistant: AssistantDefinition, messages: list[dict],
                             collections: tuple[uuid.UUID, ...], max_tokens: int | None,
                             channel: str = "api", started: float | None = None,
                             attachments: list[Attachment] | None = None, allow_write: bool = False,
                             action: tuple[uuid.UUID, bool] | None = None) -> AsyncIterator[bytes]:
        """OpenAI uyumlu akış: metin parçaları `delta.content`; araç adımları `hisar` uzantısında; son parçada
        `metadata` (kaynaklar, adımlar ve **yetkili cevap** `answer` — atıf onarımı/kaynak koruması sonrası)."""
        queue: asyncio.Queue = asyncio.Queue()
        model = f"{ASSISTANT_PREFIX}{assistant.slug}"
        base = {"id": f"chatcmpl-hisar-{uuid.uuid4().hex}", "object": "chat.completion.chunk",
                "created": int(time.time()), "model": model}

        begun = started if started is not None else time.monotonic()

        async def work() -> None:
            try:
                result = await self.run(caller, assistant, messages, collections, max_tokens, sink=queue.put,
                                        attachments=attachments, allow_write=allow_write, action=action)
            except Exception as exc:  # noqa: BLE001 — istemciye hata parçası olarak gider
                await self._record(caller, assistant, channel, begun, None, exc)
                await queue.put(("error", exc))
                return
            await self._record(caller, assistant, channel, begun, result, None)
            await queue.put(("done", result))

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
                        error: dict = {"code": code, "message": message, "request_id": request_id_var.get() or ""}
                        if isinstance(value, AppError) and value.details:
                            error["details"] = value.details
                        yield sse({"error": error})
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
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, sink=None,
                  attachments: list[Attachment] | None = None, allow_write: bool = False,
                  action: tuple[uuid.UUID, bool] | None = None) -> AgentResult:
        tenant = caller.tenant_id
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        result = AgentResult(answer="")

        # Bağlam bütçesi (ADR-032): sistem + araç şemaları sabit; kalan bütçeye geçmiş (pencere) ve araç çıktıları
        output_cap = max_tokens or await self._limits.get(tenant, Limit.REQUEST_OUTPUT_TOKENS)
        budget = input_budget(self._model_context(assistant.model), output_cap,
                              await self._limits.get(tenant, Limit.REQUEST_INPUT_TOKENS))
        # Bağlı sistemlerin araç şemaları büyük olabilir (Atlassian: araç başına 1–6 bin karakter): bütçenin
        # en çok yarısı; sığmayan araç bu koşuda verilmez, istek düşmez
        mcp, result.mcp_tools_dropped = fit_tool_schemas(await self._mcp_bindings(caller, assistant, allow_write),
                                                         int(budget * MCP_SCHEMA_SHARE))
        if result.mcp_tools_dropped:
            log.info("agent.mcp_tools_trimmed", extra={"dropped": result.mcp_tools_dropped, "kept": len(mcp)})
        toolbox = Toolbox(caller, assistant.tools, collections, self._search, self._library, mcp, self._mcp_tools)
        system_prompt = assistant.system_prompt + _mcp_guidance(mcp)
        if assistant.mcp_write and mcp and not allow_write:
            # Onaylı yazma açık ama bu kanalda (API, gömülü pencere, değerlendirme) yazma aracı yok: model "yetkili
            # birine başvurun" gibi uydurmasın, nerede yapılabildiğini söylesin (ADR-040)
            system_prompt += ("\n\nBu kanalda bağlı sistemlerde değişiklik (kayıt açma, güncelleme, yorum) "
                              "yapılamaz. Kullanıcı değişiklik isterse bunun yalnızca kurum portalının Sohbet "
                              "ekranında, kullanıcı onayıyla yapılabildiğini kısaca söyle.")
        if assistant.mcp and not mcp:
            # Bağlı sisteme ulaşılamadı: dokümansız asistanda kaynak koruması yok, uydurmasın diye açıkça söylenir
            system_prompt += ("\n\nBağlı sistemlere şu an ulaşılamıyor. O sistemlerdeki bilgiyle ilgili sorularda "
                              "cevap uydurma; sisteme şu an ulaşılamadığını söyle.")
        fixed = message_tokens({"content": system_prompt}) + estimate_tokens(json.dumps(toolbox.schemas()))
        room = budget - fixed
        history_cap = await self._limits.get(tenant, Limit.CHAT_HISTORY_TOKENS)
        messages, result.history_dropped = fit_history(messages, max(0, min(history_cap, room)))
        if total_tokens(messages) > room:
            raise AppError(*_CONTEXT_TOO_LONG)
        if result.history_dropped:
            log.info("agent.history_windowed", extra={"dropped": result.history_dropped})
        attached = bool(attachments)
        if attachments:
            # Ekler son sorudan önce ayrı ileti: kalan bütçeye (araç çıktılarına pay bırakarak) sığacak kadar
            reserve = ATTACHMENT_TOOL_RESERVE if set(assistant.tools) & {"search_documents", "get_document"} else 500
            available = max(0, room - total_tokens(messages) - reserve) * CHARS_PER_TOKEN
            text, result.attachments_truncated = attachment_message(attachments, available)
            messages = [*messages[:-1], {"role": "user", "content": text}, messages[-1]]
            log.info("agent.attachments", extra={"count": len(attachments), "truncated": result.attachments_truncated})

        async def call_model(state: _State, with_tools: bool) -> dict:
            convo, compacted = compact_tool_results(state["messages"], room)
            used = total_tokens(convo)
            if used > room:
                raise AppError(*_CONTEXT_TOO_LONG)
            result.context_tokens = max(result.context_tokens, used + fixed)
            if compacted:
                log.info("agent.tool_results_compacted", extra={"count": compacted})
            body: dict = {"model": self._model_name(assistant.model), "temperature": assistant.temperature,
                          "messages": [{"role": "system", "content": system_prompt}, *convo]}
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
            # Onay turu (ADR-040) dayanaklıdır: model kararın sonucunu anlatır
            return not assistant.require_sources or attached or bool(toolbox.sources) or (
                result.decision is not None) or any(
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
                step = toolbox.step_name(name)
                error: str | None = None
                message: str | None = None
                binding = toolbox.binding(name)
                if binding is not None and binding.write:
                    output = await propose(binding, args)
                    replies.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
                    continue
                try:
                    output = await asyncio.wait_for(toolbox.run(name, args), timeout=timeout_s)
                    ok = True
                except ToolError as exc:
                    output, ok = f"Araç başarısız: {exc}", False
                    error = "tool_error" if step.startswith("mcp:") else "failed"
                    message = _short(str(exc)) if step.startswith("mcp:") and caller.is_portal_chat else None
                except TimeoutError:
                    output, ok, error = f"Araç başarısız: {timeout_s} sn içinde yanıt vermedi", False, "timeout"
                except AppError as exc:                    # alt servis (rag, MCP geçidi) hatası: döngü sürer
                    output, ok = f"Araç başarısız: {exc.message}", False
                    error = "unreachable" if exc.code == "mcp_unreachable" else "failed"
                    message = _short(exc.message) if caller.is_portal_chat else None
                result.steps.append(Step(step, _public_args(args), ok, error, message=message))
                if sink is not None:
                    await sink({"type": "step", "tool": step, "ok": ok, "arguments": _public_args(args),
                                **({"error": error} if error else {}), **({"message": message} if message else {})})
                # Araç adı ve sonucu loglanır, içerik ve girdi loglanmaz (kural 4)
                log.info("agent.tool", extra={"tool": step if not step.startswith("mcp:") else "mcp", "ok": ok})
                replies.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": output})
            return {"messages": [*state["messages"], *replies], "turns": state["turns"] + 1}

        def route(state: _State) -> str:
            return "end" if state.get("answer") is not None else "tools"

        async def propose(binding: McpBinding, args: dict) -> str:
            """Yazma aracı çalışmaz: onay bekleyen işlem yazılır, kullanıcıya kart gider (ADR-040)."""
            if result.pending_action is not None:
                return ("Bu cevapta zaten onay bekleyen bir işlem var. Başka yazma işlemi önerme; kullanıcı önce "
                        "onu onaylasın ya da vazgeçsin.")
            assert self._pending is not None and caller.user is not None
            ttl = await self._limits.get(tenant, Limit.MCP_ACTION_TTL_S)
            saved = await self._pending.propose(tenant, caller.user, assistant.slug, binding.connection_slug,
                                                binding.tool, args, ttl)
            result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, args,
                                                   saved.expires_at.isoformat())
            result.steps.append(Step(binding.step, {}, True, None, pending=True))
            if sink is not None:
                await sink({"type": "step", "tool": binding.step, "ok": True, "arguments": {}, "pending": True})
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "pending": True})
            return ("İŞLEM YAPILMADI: bu bir yazma işlemi ve kullanıcının onayını bekliyor. Kullanıcıya ne "
                    "yapılacağını bir iki cümleyle özetle ve cevabın altındaki karttan onaylamasını iste. İşlemin "
                    "yapıldığını, kayıt numarası oluştuğunu ya da sonucunu söyleme.")

        if action is not None:
            messages = await self._decide(caller, assistant, toolbox, result, messages, action, timeout_s, sink)
        elif assistant.prefetch_search and "search_documents" in assistant.tools:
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
        if assistant.require_sources and not attached and not result.sources and result.decision is None and not any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith("mcp:"))
                for step in result.steps):
            # Dayanak yok: modelin metni (genel bilgiden uydurma olabilir) kullanıcıya gitmez
            result.answer = NOT_FOUND_ANSWER if collections else NO_COLLECTIONS_ANSWER
            result.not_found = "no_match" if collections else "no_collections"
            if caller.is_portal_chat:     # aranan koleksiyonların adı: yalnızca portal kullanıcısına (zaten görür)
                try:
                    result.searched_collections = await self._library.collection_names(tenant, collections)
                except Exception:  # noqa: BLE001 — ad yoksa cevap yine gider
                    log.warning("agent.collection_names_failed")
            log.info("agent.ungrounded_answer_replaced", extra={"collections": len(collections)})
        return result


    async def _decide(self, caller: CallerKey, assistant: AssistantDefinition, toolbox: Toolbox,
                      result: AgentResult, messages: list[dict], action: tuple[uuid.UUID, bool], timeout_s: int,
                      sink) -> list[dict]:
        """Kullanıcının kararı (ADR-040): işlem kilitlenip karar yazılır; onaysa araç müşterinin anahtarıyla
        çalışır (ADR-009). Sonuç modele araç çağrısı + sonucu olarak verilir, model kullanıcıya anlatır."""
        action_id, approve = action
        assert self._pending is not None and caller.user is not None
        pending = await self._pending.decide(caller.tenant_id, action_id, caller.user, assistant.slug, approve)
        found = toolbox.write_binding(pending.connection_slug, pending.tool)
        name = found[0] if found else re.sub(r"[^A-Za-z0-9_-]", "_", f"{pending.connection_slug}__{pending.tool}")[:64]
        step = found[1].step if found else f"mcp:{pending.connection_slug}/{pending.tool}"
        error: str | None = None
        message: str | None = None
        if not approve:
            output, ok, status, error = ("Kullanıcı bu işlemi onaylamadı; işlem YAPILMADI. Bunu kısaca belirt.",
                                         False, "rejected", "rejected")
        elif found is None:
            output, ok, status, error = ("İşlem yapılamadı: bu araç artık açık değil ya da bağlantı kaldırıldı.",
                                         False, "failed", "failed")
        else:
            try:
                output = await asyncio.wait_for(toolbox.run(name, pending.arguments, confirmed=True), timeout=timeout_s)
                ok, status = True, "approved"
            except ToolError as exc:
                output, ok, status, error = f"Araç başarısız: {exc}", False, "failed", "tool_error"
                message = _short(str(exc))
            except TimeoutError:
                output, ok, status, error = (f"Araç başarısız: {timeout_s} sn içinde yanıt vermedi", False, "failed",
                                             "timeout")
            except AppError as exc:
                output, ok, status = f"Araç başarısız: {exc.message}", False, "failed"
                error = "unreachable" if exc.code == "mcp_unreachable" else "failed"
            if not ok:
                await self._pending.failed(caller.tenant_id, action_id)
        result.decision = ActionDecision(action_id, status)
        result.steps.append(Step(step, {}, ok, error, message=message))
        if sink is not None:
            await sink({"type": "step", "tool": step, "ok": ok, "arguments": {}, **({"error": error} if error else {}),
                        **({"message": message} if message else {})})
        log.info("agent.tool", extra={"tool": "mcp", "ok": ok, "decision": status})
        call_id = f"action-{action_id.hex[:12]}"
        return [*messages,
                {"role": "assistant", "content": "", "tool_calls": [{"id": call_id, "type": "function", "function": {
                    "name": name, "arguments": json.dumps(pending.arguments, ensure_ascii=False)}}]},
                {"role": "tool", "tool_call_id": call_id, "content": output}]

    async def _mcp_bindings(self, caller: CallerKey, assistant: AssistantDefinition,
                            allow_write: bool = False) -> dict[str, McpBinding]:
        """Asistanın onaylı bağlantılarındaki, takıma açılmış araçlar. Yazma araçları (ADR-040) yalnızca
        `allow_write` iken ve onaylı işaretli olarak. Bağlı sisteme ulaşılamazsa asistan araçsız sürer — cevap
        yine dokümanlardan (ADR-021)."""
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
            write = tool in server.write_tools
            if write and not allow_write:
                continue
            short = re.sub(r"[^A-Za-z0-9_-]", "_", f"{server.slug}__{tool}")[:64]
            out[short] = McpBinding(spec.name, server.name, tool, spec.description, spec.input_schema, server.slug,
                                    write, server.context)
        return out

    @staticmethod
    async def _prefetch(toolbox: Toolbox, result: AgentResult, messages: list[dict], timeout_s: int) -> list[dict]:
        """İlk aramayı ajan yapar; model sonucu bir araç çağrısı gibi görür (yeniden arama yapabilir)."""
        args = {"query": messages[-1]["content"][:500]}
        error = None
        try:
            output, ok = await asyncio.wait_for(toolbox.run("search_documents", args), timeout=timeout_s), True
        except (ToolError, AppError, TimeoutError) as exc:
            output, ok = f"Araç başarısız: {getattr(exc, 'message', None) or exc or 'zaman aşımı'}", False
            error = "timeout" if isinstance(exc, TimeoutError) else "failed"
        result.steps.append(Step("search_documents", _public_args(args), ok, error))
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


def fit_tool_schemas(mcp: dict[str, McpBinding], cap_tokens: int) -> tuple[dict[str, McpBinding], int]:
    """Sunucunun bildirdiği sırayla, şemaları bütçeye sığan araçlar; (kalanlar, düşen sayısı)."""
    kept: dict[str, McpBinding] = {}
    used = 0
    for name, b in mcp.items():
        cost = estimate_tokens(json.dumps(b.schema, ensure_ascii=False) + b.description) + 20
        if used + cost <= cap_tokens:
            kept[name] = b
            used += cost
    return kept, len(mcp) - len(kept)


def _mcp_guidance(mcp: dict[str, McpBinding]) -> str:
    if not mcp:
        return ""
    names = ", ".join(dict.fromkeys(b.connection for b in mcp.values()))
    text = (f"\n\nBağlı sistemler (canlı veri): {names}. Bu sistemlerdeki bilgiyle ilgili sorularda ilgili aracı "
            "HEMEN çağır; ne yapacağını, hangi sorguyu çalıştıracağını anlatma ya da kullanıcıya sorgu önerme — "
            "aracı çalıştır ve sonucunu ver. Cevabın hangi sistemden geldiğini belirt. Araç sonucunda olmayan "
            "bilgiyi uydurma.")
    contexts = dict.fromkeys((b.connection, b.context) for b in mcp.values() if b.context)
    if contexts:
        # Kurumun bağlantı bilgisi (site adresi, varsayılan proje…): araçların istediği site / bulut kimliği
        # (cloudId) gibi değerler buradan; kullanıcıya sorma
        text += "".join(f"\n{name} bağlantı bilgisi: {context}" for name, context in contexts)
        text += ("\nAraçların istediği site adresi, bulut kimliği (cloudId), proje anahtarı gibi değerleri bu "
                 "bağlantı bilgisinden al; kullanıcı başka bir değer söylemedikçe ona sorma.")
    text += ("\nBir araç hata dönerse tahmin yürütme ya da genel bilgi verme: işlemin yapılamadığını ve sistemin "
             "döndürdüğü hatayı kısaca kullanıcıya söyle.")
    writes = [b.tool for b in mcp.values() if b.write]
    if writes:
        text += (f"\nYazma araçları ({', '.join(writes)}) yalnızca kullanıcı açıkça bir değişiklik isterse çağrılır. "
                 "Çağırdığında işlem hemen yapılmaz: kullanıcıya onay kartı gösterilir. Kullanıcı onaylamadan "
                 "işlemin yapıldığını söyleme. Gerekli alanları (ör. proje, başlık) bilmiyorsan önce okuma "
                 "araçlarıyla bul ya da kullanıcıya sor.")
    return text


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
            "steps": [{"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
                       **({"pending": True} if s.pending else {}), **({"message": s.message} if s.message else {})}
                      for s in result.steps],
            **({"not_found": {"reason": result.not_found, "collections": list(result.searched_collections)}}
               if result.not_found else {}),
            "context": {"history_dropped": result.history_dropped, "estimated_tokens": result.context_tokens,
                        **({"mcp_tools_dropped": result.mcp_tools_dropped} if result.mcp_tools_dropped else {})},
            **({"attachments": {"truncated": True}} if result.attachments_truncated else {}),
            **({"pending_action": {"id": str(a.id), "connection": a.connection, "tool": a.tool,
                                   "arguments": a.arguments, "expires_at": a.expires_at}}
               if (a := result.pending_action) else {}),
            **({"action": {"id": str(d.id), "status": d.status}} if (d := result.decision) else {}),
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


def _now() -> float:
    return time.monotonic()


def _wall(started: float) -> datetime:
    """Monoton başlangıç → duvar saati (koşu kaydı için)."""
    return datetime.now(UTC) - timedelta(seconds=time.monotonic() - started)


def _action(body: dict) -> tuple[uuid.UUID, bool] | None:
    """metadata.hisar_action = {id, decision: approve | reject} (yalnızca portal sohbet anahtarından okunur)."""
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    raw = meta.get("hisar_action")
    if not isinstance(raw, dict):
        return None
    if raw.get("decision") not in ("approve", "reject"):
        raise AppError("validation_error", 422, "Karar: approve ya da reject")
    try:
        return uuid.UUID(str(raw.get("id"))), raw["decision"] == "approve"
    except ValueError:
        raise AppError("validation_error", 422, "İşlem kimliği geçersiz") from None


def _channel(caller: CallerKey, body: dict) -> str:
    """Koşu kanalı (ADR-031). Değerlendirme koşusu portal anahtarıyla gelir ve kendini işaretler: sağlık
    ölçülerine girmez. İşareti başka anahtar koysa yalnızca kendi kurumunun ölçüsünü etkiler."""
    meta = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    if caller.is_portal_chat and meta.get("hisar_channel") == "eval":
        channel = "eval"
    else:
        channel = "portal" if caller.is_portal_chat else "embed" if caller.is_embed else "api"
    return channel if channel in CHANNELS else "api"


def _short(text: str) -> str:
    """Kullanıcıya gösterilecek kısa hata metni (tek satır, ≤ 300 karakter)."""
    return " ".join(text.split())[:300]

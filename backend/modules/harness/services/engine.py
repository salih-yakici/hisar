"""Ajan motoru (docs/07, H20 adım 3): bir asistan çalıştırması — araçlar, katmanlı talimat, bağlam bütçesi, harness
(LangChain `create_agent`, ADR-041) ve sonuç. Portal, API, gömme, değerlendirme, önizleme ve alt asistan aynı yoldan
geçer (Ç4); farklar `RunContext` ve ara katman yapılandırmasında.

Model çağrısı ModelGateway portundan (GatewayChatModel), müşterinin anahtarıyla (ADR-009).
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.types import Command

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.assistant import AssistantDefinition, agent_id
from modules.harness.domain.attachments import Attachment, attachment_message
from modules.harness.domain.browser import WRITE as WEB_WRITE
from modules.harness.domain.context import CONTEXT_TOO_LONG_MESSAGE, current_question, input_budget
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.policy import Decision
from modules.harness.domain.prompt import Connection, HarnessPrompt, PromptEnvironment, TenantClock, compose
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_trail import RUN_KEY, SEALED_KEY, THREAD_KEY, seal_step
from modules.harness.domain.subtask import SUB_TASK_TOOL, SharedSessions
from modules.harness.domain.subtask import tool_schema as subtask_schema
from modules.harness.ports import (
    AssistantCatalog,
    Calculator,
    Library,
    McpTools,
    ModelGateway,
    PendingActions,
    SearchGateway,
    TaskAutonomy,
    TenantLimits,
    ToolCatalog,
)
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.context_summary import fit_history, new_summary, summary_layer, with_summary
from modules.harness.services.gateway_model import GatewayChatModel, to_langchain
from modules.harness.services.harness import (
    AWAITING_APPROVAL,
    HisarMiddleware,
    build_agent,
    context_budget,
    delegate_tool,
    hisar_tool,
    tool_schema,
)
from modules.harness.services.harness_tools import DelegateTool, SearchTool, reopened
from modules.harness.services.long_memory import (
    PROPOSE_MEMORY,
    RECALL,
    REMEMBER,
    REMEMBER_USER,
    memory_context,
    open_memory,
)
from modules.harness.services.retrieval_router import RetrievalRouter
from modules.harness.services.run_layers import (
    RunState,
    Sink,
    execute_tool,
    limit_layer,
    page_cleanup,
    plan_layer,
    prompt_hints,
    recursion_limit,
    stream_graph,
)
from modules.harness.services.run_result import add_usage, finish_answer, trace_event
from modules.harness.services.run_resume import resume_thread, sealed_thread
from modules.harness.services.subtask_tool import SubTaskTool, scoped_browser
from modules.harness.services.token_budget import TOKEN_CHARS, TOKEN_COUNTER
from modules.harness.services.tool_layers import tool_layers
from modules.harness.services.tool_middleware import PLAN_TOOL, ROOT, ApprovalScope, SubRun, ToolRun, restore_trail
from modules.harness.services.tool_setup import (
    DELEGATE_TOOL,
    SEARCH_TOOLS,
    SEARCH_TOOLS_SCHEMA,
    ToolSetup,
    delegate_schema,
    fit_tool_schemas,
)
from modules.harness.services.toolbox import Toolbox
from modules.studio.contract import WaitPhraseSource

log = logging.getLogger("hisar.agent")
ATTACHMENT_MIN_RESERVE = 500        # doküman aracı olmayan asistanda ek varken model cevabı dışında bırakılan pay
class AgentEngine:
    def __init__(self, *, models: ModelGateway, limits: TenantLimits, search: SearchGateway, library: Library,
                 store: AssistantCatalog, resolver: AssistantResolver, setup: ToolSetup,
                 mcp_directory: ToolCatalog | None, mcp_tools: McpTools | None, pending: PendingActions | None,
                 checkpoints: Callable[[uuid.UUID], Awaitable[Any]] | None, harness: HarnessPrompt | None,
                 clock: TenantClock, model_name: Callable[[str], str], model_context: Callable[[str], int],
                 model_fallback: Callable[[str], str | None], calculator: Calculator | None,
                 autonomy: TaskAutonomy | None = None, stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None,
                 members: Callable[[Any, str], Awaitable[bool]] | None = None,
                 wait_phrases: WaitPhraseSource | None = None) -> None:
        """`autonomy`: görevin onaysız yazmaları (OT O3; yoksa kademe 3'te de her yazma onaya düşer). `stores`:
        kiracı → LangGraph store (görev belleği, OT O4; yoksa bellek araçları verilmez). `wait_phrases`: kurumun
        bekleme ifadeleri (göç 0096); akışlı koşuda araç başlarken durum satırı ve ara cümle (yoksa olay yok)."""
        self._models, self._limits, self._search, self._library = models, limits, search, library
        self._store, self._resolver, self._setup = store, resolver, setup
        self._mcp_directory, self._mcp_tools, self._pending = mcp_directory, mcp_tools, pending
        self._checkpoints, self._harness, self._clock = checkpoints, harness, clock
        self._model_name, self._model_context, self._model_fallback = model_name, model_context, model_fallback
        self._calculator, self._autonomy, self._stores = calculator, autonomy, stores
        self._wait_phrases, self._members = wait_phrases, members
        self._router = RetrievalRouter(models, limits, model_name)          # arama kipi (RM)

    async def run(self, ctx: RunContext, assistant: AssistantDefinition, messages: list[dict[str, Any]],
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, *, sink: Sink | None = None,
                  attachments: list[Attachment] | None = None, write: Decision = "deny",
                  action: ApprovalDecision | None = None, sub: SubRun = ROOT) -> AgentResult:
        """Bir çalıştırma (kök ya da alt asistan, ADR-047, ADR-054; H20 adım 5). Alt asistan üstün aracının içinde iç
        içe grafik olarak koşar: checkpoint'i ve interrupt'ı kökün thread'inde, LangGraph ad alanlarıyla; kendi
        thread'i ve checkpointer'ı yoktur (`sub`). `sink`: akış olayları."""
        r = await self._start(ctx, assistant, collections, max_tokens, write, sub)
        await self._select_tools(r, messages, attachments)
        r.long_memory = await open_memory(ctx, assistant, self._limits, self._stores, lambda text: self._models.embed(
            ctx.caller, self._model_name("embedding"), text), self._members) if sub.depth == 0 else None
        r.plan_on = assistant.planning and sub.depth == 0     # uzun işte plan (AM2): kök çalıştırmada
        await self._prompt(r, messages)
        messages = await self._fit_context(r, messages, attachments, action)
        resume = await self._checkpoint(r, action)
        messages = await self._prefetch(r, messages, action, sink)
        agent, config = await self._graph(r)
        final = await self._invoke(r, agent, config, messages, resume, action, sink)
        return await self._finish(r, agent, config, final)

    async def _start(self, ctx: RunContext, assistant: AssistantDefinition, collections: tuple[uuid.UUID, ...],
                     max_tokens: int | None, write: Decision, sub: SubRun) -> RunState:
        """Koşu kurulumu: kurumun saati, tur ve süre sınırları, bağlam bütçesi (ADR-032)."""
        tenant = ctx.caller.tenant_id
        timezone, now = await self._clock(tenant)          # kurumun dilimi ve saati (DZ3 A5)
        # Tur sınırı: asistanın kendi değeri (sihirbaz › Davranış, TB1.3), kurum kısıtı tavan
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        output_cap = max_tokens or await self._limits.get(tenant, Limit.REQUEST_OUTPUT_TOKENS)
        budget = input_budget(self._model_context(assistant.model), output_cap,
                              await self._limits.get(tenant, Limit.REQUEST_INPUT_TOKENS))
        return RunState(ctx, assistant, collections, max_tokens, write, sub, timezone, now, max_turns, timeout_s,
                        budget, sub.result if sub.result is not None else AgentResult(answer=""))

    async def _select_tools(self, r: RunState, messages: list[dict[str, Any]],
                            attachments: list[Attachment] | None) -> None:
        """Araç seçimi: katalog ve anlamsal seçim (ADR-048; soruya en yakın araçlar, kalanlar `search_tools` ile),
        kod çalıştırma, tarayıcı (TA: yalnızca kök; yazma kapalıysa yazan araçlar yok), alt asistan ve alt görev."""
        ctx, assistant, tenant, depth, shared = r.ctx, r.assistant, r.ctx.caller.tenant_id, r.sub.depth, r.sub.shared
        chosen, spare, r.blocked = await self._setup.mcp_bindings(
            ctx, assistant, allow_write=r.write != "deny" and assistant.mcp_write and not assistant.subtasks,
            question=current_question(messages))
        r.mcp, r.result.mcp_tools_dropped = fit_tool_schemas(  # şemalar büyük olabilir; sığmayan araç verilmez
            chosen, r.budget * await self._limits.get(tenant, Limit.MCP_SCHEMA_BUDGET_PCT) // 100)
        r.spare = {**spare, **{k: v for k, v in chosen.items() if k not in r.mcp}}
        if r.result.mcp_tools_dropped:
            log.info("agent.mcp_tools_trimmed", extra={"dropped": r.result.mcp_tools_dropped, "kept": len(r.mcp)})
        r.code = (shared.code if assistant.code_exec else None) if shared else await self._setup.code_tools(
            ctx, assistant, attachments or [], depth)
        r.own_browser = await self._setup.browser_tools(ctx, assistant, write=r.write != "deny"
                                                        and not assistant.browser_read_only) if depth == 0 else None
        r.browser = scoped_browser(r.own_browser, shared, assistant, r.write)
        r.toolbox = Toolbox(ctx.caller, assistant.tools, r.collections, self._search, self._library, r.mcp,
                            self._mcp_tools, assistant.skills, r.code, calculator=self._calculator, browser=r.browser,
                            document_chars=await self._limits.get(tenant, Limit.DOCUMENT_RESULT_CHARS))
        r.web_write = r.browser is not None and any(n in WEB_WRITE for n in r.browser.tools())
        r.delegates = await self._resolver.delegates(tenant, assistant, depth, r.sub.chain)
        r.subtasks = assistant.subtasks and depth == 0

    async def _prompt(self, r: RunState, messages: list[dict[str, Any]]) -> None:
        """Katmanlı talimat (docs/19 §3.1: platform > kurum > asistan > ortam), araç şemaları, sabit kısmın jetonu."""
        assistant, mcp, write = r.assistant, r.mcp, r.write
        env = PromptEnvironment(
            today=r.now().date(), channel=r.ctx.channel, timezone=r.timezone,
            connections=tuple(dict.fromkeys(Connection(b.connection, b.context) for b in mcp.values())),
            write_tools=tuple(b.tool for b in mcp.values() if b.write and write == "approve"),
            # Onaylı yazma açık ama bu kanalda yazma aracı yok: model nerede yapılabildiğini söylesin (ADR-040)
            write_blocked=assistant.mcp_write and bool(mcp) and write == "deny",
            extra=prompt_hints(r) + (await memory_context(r.long_memory, messages)),
            # Ulaşılamadı / erişim yok (YT3 K9) ayrı: dokümansız asistanda kaynak koruması yok, uydurmasın diye söylenir
            unreachable=bool(assistant.mcp) and not mcp and r.blocked != "all", access_blocked=r.blocked != "none")
        r.system_prompt = compose(self._harness, await self._store.tenant_instructions(r.ctx.caller.tenant_id),
                                  assistant.system_prompt, env,
                                  tuple((k.slug, k.name, k.description) for k in assistant.skills),
                                  sealed=assistant.sealed)
        r.result.harness_version = self._harness.version if self._harness else None
        r.tool_schemas = r.toolbox.schemas() + ([delegate_schema(r.delegates)] if r.delegates else []) + (
            [subtask_schema(assistant)] if r.subtasks else []) + ([SEARCH_TOOLS_SCHEMA] if r.spare else []) + (
            r.long_memory.schemas() if r.long_memory else [])
        r.fixed = TOKEN_COUNTER([SystemMessage(r.system_prompt)], tools=[*r.tool_schemas])
        r.room = r.budget - r.fixed

    async def _fit_context(self, r: RunState, messages: list[dict[str, Any]], attachments: list[Attachment] | None,
                           action: ApprovalDecision | None) -> list[dict[str, Any]]:
        """Bağlam bütçesi (ADR-032): geçmiş penceresi ya da özet kipi (AM2), sonra ekler (son sorudan önce)."""
        tenant, result = r.ctx.caller.tenant_id, r.result
        r.history_cap = await self._limits.get(tenant, Limit.CHAT_HISTORY_TOKENS)
        # Portal konuşmasında özet kipi (AM2): eski geçmiş düşmez, özetlenir; durumsuz kanallarda bugünkü pencere
        r.summarize_history = r.ctx.summary is not None and r.sub.depth == 0 and action is None
        messages, result.history_dropped = fit_history(
            messages, max(0, r.room if r.summarize_history else min(r.history_cap, r.room)))
        r.history_count = len(messages) - 1                  # gelen geçmiş (son soru hariç), ekten önce
        if TOKEN_COUNTER(messages) > r.room:
            raise AppError.shared(Shared.CONTEXT_TOO_LONG, CONTEXT_TOO_LONG_MESSAGE)
        if result.history_dropped:
            log.info("agent.history_windowed", extra={"dropped": result.history_dropped})
        r.attached = bool(attachments)
        if attachments:
            reserve = await self._limits.get(tenant, Limit.ATTACHMENT_TOOL_RESERVE_TOKENS) \
                if set(r.assistant.tools) & {"search_documents", "get_document"} else ATTACHMENT_MIN_RESERVE
            available = max(0, r.room - TOKEN_COUNTER(messages) - reserve) * TOKEN_CHARS
            text, result.attachments_truncated = attachment_message(attachments, available)
            messages = [*messages[:-1], {"role": "user", "content": text}, messages[-1]]
            log.info("agent.attachments", extra={"count": len(attachments), "truncated": result.attachments_truncated})
        return messages

    async def _checkpoint(self, r: RunState, action: ApprovalDecision | None) -> Command[Any] | None:
        """Kesintili çalıştırma (ADR-044, arka plan koşusu H20 7b): durum checkpointer'da; alt asistan kökünkini iç içe
        kullanır. Kurtarma (DBOS): thread'in son checkpoint'i bu koşununsa grafik oradan sürer."""
        ctx, nested, scope = r.ctx, r.sub.depth > 0, r.sub.scope
        pausable = (r.write == "approve" and (any(b.write for b in r.mcp.values()) or r.web_write)) or (
            (bool(r.delegates) or r.subtasks or r.assistant.plan_approval) and ctx.approvals_ready
            and ctx.channel in ("portal", "api", "embed")) \
            or ctx.durable \
            or ctx.thread is not None or (r.long_memory is not None and ctx.approvals_ready)
        r.saver = await self._checkpoints(ctx.caller.tenant_id) \
            if pausable and not nested and self._checkpoints is not None else None
        if ctx.thread is not None and not nested and r.saver is None:
            raise AppError("internal_error", 500, "Thread koşusu checkpointer olmadan yürütülemez")
        # Thread koşusu kendi thread'inde (8a); arka plan koşusunun thread'i koşu kimliği (7b); yoksa geçici
        r.thread = scope.thread if nested and scope is not None else (
            (ctx.thread or (str(ctx.run_id) if ctx.durable else str(uuid.uuid4()))) if r.saver is not None else None)
        # Öneriler kökün thread'ine bağlanır; bu çalıştırmada öneri hakkı tek (paralel çağrılarda ve alt asistanlarda)
        r.approvals = scope or ApprovalScope(r.thread or "", "", r.assistant.slug, [])
        resume: Command[Any] | None = None
        r.resumed = action is not None
        if action is not None:
            r.thread = await resume_thread(self._pending, ctx, r.assistant, action, r.saver)
            resume = Command(resume=action.resume())
            r.approvals.thread = r.thread              # kök: öneriler devam edilen thread'e bağlı
        if r.own_browser is not None:
            r.own_browser.bind(r.thread)        # onayla duran koşu sürünce aynı tarayıcı (aynı sayfa) bulunur
        if ctx.recovering and not nested and r.saver is not None and r.thread is not None:
            last = await r.saver.aget_tuple({"configurable": {"thread_id": r.thread}})
            r.recovered = last is not None and last.metadata.get(RUN_KEY) == str(ctx.run_id)
        return resume

    async def _prefetch(self, r: RunState, messages: list[dict[str, Any]], action: ApprovalDecision | None,
                        sink: Sink | None) -> list[dict[str, Any]]:
        """Araç katmanlarının ortak durumu (H20 adım 2) ve arama kipiyle ön arama (ilk turda, sürmeyen koşuda)."""
        assistant, tenant = r.assistant, r.ctx.caller.tenant_id
        r.tool_run = ToolRun(assistant, r.write, r.toolbox, r.result, r.timeout_s, self._limits, r.approvals,
                             thread=r.thread, pending=self._pending, directory=self._mcp_directory,
                             hint=self._setup.hint,
                             harness_tools=frozenset({DELEGATE_TOOL, SUB_TASK_TOOL, SEARCH_TOOLS, REMEMBER, RECALL,
                                                      REMEMBER_USER, PROPOSE_MEMORY}), autonomy=self._autonomy,
                             wait=await self._wait_phrases.effective(tenant)
                             if sink is not None and self._wait_phrases is not None else {})
        if action is not None or "search_documents" not in assistant.tools or r.sub.resuming or r.recovered \
                or not await self._router.wants_search(r, messages):       # arama kipi (RM): tek karar yeri
            return messages
        if sink is not None and (event := r.tool_run.started_event("search_documents")):   # ön arama da duyurulur
            await sink(event)
        messages = await self._setup.prefetch(r.toolbox, r.result, messages, r.timeout_s,
                                              str(r.ctx.run_id) if r.ctx.run_id else None)
        r.result.steps[-1] = seal_step(r.result.steps[-1], sealed=assistant.sealed, hide_tools=assistant.hide_tools)
        if sink is not None:
            last = r.result.steps[-1]
            await sink({"type": "step", "tool": last.tool, "ok": last.ok, "arguments": last.arguments})
        return messages

    async def _graph(self, r: RunState) -> tuple[Any, dict[str, Any]]:
        """Harness (ADR-041): create_agent döngüsü + Hisar ara katmanları, araçlar, çerçeve yapılandırması."""
        ctx, assistant, tenant = r.ctx, r.assistant, r.ctx.caller.tenant_id
        r.model = GatewayChatModel(gateway=self._models, caller=ctx.caller,
                                   model_name=self._model_name(assistant.model), temperature=assistant.temperature,
                                   max_tokens=r.max_tokens,
                                   tags_metadata=[f"t:{tenant}:{agent_id(assistant.slug)}"],   # ADR-018 etiketi
                                   session_id=str(ctx.run_id or uuid.uuid4()),     # Langfuse: izler koşuya göre
                                   # LiteLLM'in son kullanıcı kimliği tüm sistemde ortak: kiracı önekiyle (8d)
                                   end_user=f"t:{tenant}:{ctx.end_user}" if ctx.end_user else None)
        fallback_name = self._model_fallback(assistant.model) if await self._limits.get(
            tenant, Limit.AGENT_FALLBACK_ENABLED) else None
        allowed = [x["function"]["name"] for x in r.tool_schemas] + ([PLAN_TOOL] if r.plan_on else [])
        middleware = HisarMiddleware(allowed=allowed, max_turns=r.max_turns,
                                     on_response=partial(add_usage, r.result),
                                     retries=await self._limits.get(tenant, Limit.AGENT_EMPTY_RETRIES),
                                     fallback=r.model.model_copy(update={"model_name": fallback_name})
                                     if fallback_name else None, on_event=partial(trace_event, r.result),
                                     proposed=lambda: r.result.pending_action is not None, now=r.now)
        tools = self._tools(r)
        layers = tool_layers(r.tool_run, lambda name: hisar_tool(tool_schema(tools[name]),
                                                                 execute_tool(r.toolbox, name, confirmed=True)))
        # Bağlam özeti (AM2): bütçe aşılmadan önce eski kısım özetlenir (portal konuşmasında geçmiş eşiğiyle)
        summary = await summary_layer(r.model, self._limits, tenant, r.room,
                                      r.history_cap if r.summarize_history else None)
        pages = await page_cleanup(self._limits, tenant, tools) if r.browser is not None else None
        agent = build_agent(r.model, list(tools.values()), r.system_prompt, [
            middleware, *([summary] if summary else []), context_budget(r.room, r.measured, pages),
            *plan_layer(enabled=r.plan_on),
            *await limit_layer(self._limits, tenant, r.sub.shared, allowed, r.browser), *layers],
            checkpointer=r.saver, context_schema=RunContext, response_format=r.sub.response_format)
        config: dict[str, Any] = {"recursion_limit": recursion_limit(agent, r.max_turns)}
        if r.saver is not None:                # kök: kendi thread'i; alt asistan kökünkini iç içe kullanır
            config["configurable"] = {"thread_id": r.thread}
            if ctx.run_id is not None:         # checkpoint'in hangi koşuya ait olduğu (kurtarma)
                config["metadata"] = {RUN_KEY: str(ctx.run_id)}
            if ctx.thread is not None:         # thread'in durumu kalıcı: saklama işi süpürmez (H20 adım 8a)
                config.setdefault("metadata", {})[THREAD_KEY] = True
            # Mühürlü ajan koştuysa thread'in durumu dışarı içeriksiz (MP D3); işaret thread'de kalır: sonraki
            # mühürsüz koşunun checkpoint'i de öncekilerin araç iletilerini taşır
            if assistant.sealed or (ctx.thread is not None and await sealed_thread(r.saver, r.thread)):
                config.setdefault("metadata", {})[SEALED_KEY] = True
        return agent, config

    def _tools(self, r: RunState) -> dict[str, Any]:
        """Kutunun ve yedekteki (izin listesinde değil, model görmez) araçlar, alt asistan, alt görev, arama, bellek."""
        ctx, sub, durable = r.ctx, r.sub, r.sub.resuming or r.resumed or r.recovered
        hidden = [{"type": "function", "function": {
            "name": n, "description": f"[{b.connection}] {b.description}"[:1000], "parameters": b.schema}}
            for n, b in r.spare.items()]
        tools = {x["function"]["name"]: hisar_tool(x, execute_tool(r.toolbox, x["function"]["name"]))
                 for x in r.tool_schemas + hidden}
        if r.delegates:
            tools[DELEGATE_TOOL] = delegate_tool(tool_schema(tools[DELEGATE_TOOL]), DelegateTool(
                ctx, r.tool_run, r.delegates, self._resolver, self._limits, self.run,
                r.saver is not None or (sub.depth > 0 and r.thread is not None), sub.depth, sub.chain, sub.deadline,
                durable))
        if r.subtasks:
            tools[SUB_TASK_TOOL] = delegate_tool(tool_schema(tools[SUB_TASK_TOOL]), SubTaskTool(
                ctx, r.tool_run, r.collections, self._resolver, self._limits, self.run,
                r.saver is not None, sub.chain, sub.deadline, durable,
                SharedSessions(r.code, r.own_browser)), subtask=True)
        if r.spare:
            tools[SEARCH_TOOLS] = SearchTool(ctx, r.tool_run, self._setup, r.spare).as_tool(SEARCH_TOOLS_SCHEMA)
        if r.long_memory is not None:
            r.long_memory.add_step = r.tool_run.add_step
            tools.update({n: hisar_tool(schema, call) for n, (schema, call) in r.long_memory.tools().items()})
        return tools

    async def _invoke(self, r: RunState, agent: Any, config: dict[str, Any], messages: list[dict[str, Any]],
                      resume: Command[Any] | None, action: ApprovalDecision | None,
                      sink: Sink | None) -> dict[str, Any]:
        """Grafiği koşturur (akışlıysa olaylarla); koşu bitince tarayıcı ve kod oturumu kapanır, çıktılar teslim."""
        history = to_langchain(messages)
        if r.summarize_history:                # özet kipi (AM2): gelen geçmiş kimlikli, saklı özet başta
            history = with_summary(history, r.history_count, r.ctx.summary)
        graph_input: Any = resume if resume is not None else {"messages": history}
        snapshot = await reopened(agent, config, r.toolbox, r.spare, resumed=resume is not None or r.recovered)
        if r.recovered and snapshot is not None:
            # Karar uygulanmadan düştüyse onay hâlâ bekliyor: karar yeniden verilir; yoksa son süper adımdan sürer
            graph_input = resume if resume is not None and snapshot.interrupts else None
            if action is None:     # ilk çalıştırma: düşmeden önceki adımlar ve kaynaklar araç iletilerinden
                restore_trail(snapshot.values.get("messages") or [], r.result, r.toolbox, str(r.ctx.run_id))
        try:
            if sink is None:
                return await agent.ainvoke(graph_input, config=config, context=r.ctx)
            return await stream_graph(r, agent, graph_input, config, sink)
        finally:
            await self._close_sessions(r)

    async def _close_sessions(self, r: RunState) -> None:
        if r.own_browser is not None:     # koşu bitince kapanır; onayda durduysa karar gelene kadar açık kalır
            await r.own_browser.finish(keep=r.result.pending_action is not None)
        if r.code is not None and r.sub.shared is None:   # oturum her durumda kapanır; çıktılar teslim edilir
            tenant = r.ctx.caller.tenant_id
            r.result.files = await r.code.finish(self._setup.saver(r.ctx, r.assistant),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_FILES_MAX),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_MAX_BYTES))
            r.result.sandbox = r.code.isolation

    async def _finish(self, r: RunState, agent: Any, config: dict[str, Any], final: dict[str, Any]) -> AgentResult:
        """Son durumdan cevap; onayda durduysa durum saklanır, değilse thread silinir; `finish_answer`."""
        result, saver, ctx = r.result, r.saver, r.ctx
        if r.summarize_history:
            result.summary, result.summary_covered = new_summary(final.get("messages") or [], r.history_count)
        result.fallback_used = bool(final.get("hisar_fallback"))   # son durumdan (Ç3)
        last = (final.get("messages") or [None])[-1]
        answer = last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""
        result.structured = final.get("structured_response")
        answer = getattr(result.structured, "summary", None) or answer
        if saver is not None and r.thread is not None:
            if result.pending_action is not None:
                # Onayda durdu: durum karar ya da süre dolana kadar saklanır (süpürücü siler)
                answer = answer.strip() or AWAITING_APPROVAL
            elif ctx.thread is None:
                await saver.adelete_thread(r.thread)          # kesintisiz bitti: durum tutulmaz (thread'inki kalır)
        result = await finish_answer(result, answer, r.assistant, r.toolbox.sources, r.collections,
                                     attached=r.attached, caller=ctx.caller, library=self._library)
        if result.guarded and saver is not None and ctx.thread is not None and isinstance(last, AIMessage):
            # Thread'in durumu da sızan metni taşımasın: aynı ileti kimliğiyle sabit cevap (LangGraph add_messages)
            await agent.aupdate_state(config, {"messages": [AIMessage(content=result.answer, id=last.id)]})
        return result

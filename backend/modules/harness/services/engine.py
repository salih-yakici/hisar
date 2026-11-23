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

from langchain_core.messages import AIMessage, AIMessageChunk, SystemMessage
from langgraph.types import Command

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.assistant import GROUNDED_WITHOUT_SOURCES, AssistantDefinition, agent_id
from modules.harness.domain.attachments import Attachment, attachment_message
from modules.harness.domain.browser import HINT as BROWSER_HINT
from modules.harness.domain.browser import READ_ONLY_HINT
from modules.harness.domain.browser import WRITE as WEB_WRITE
from modules.harness.domain.context import CONTEXT_TOO_LONG_MESSAGE, current_question, input_budget
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.policy import Decision
from modules.harness.domain.prompt import VOICE_HINT, Connection, HarnessPrompt, PromptEnvironment, TenantClock, compose
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_trail import RUN_KEY, SEALED_KEY, THREAD_KEY, seal_step
from modules.harness.domain.subtask import SUB_TASK_STEP, SUB_TASK_TOOL, SharedSessions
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
from modules.harness.services.run_layers import limit_layer, page_cleanup, plan_layer, recursion_limit
from modules.harness.services.run_result import add_usage, finish_answer, trace_event
from modules.harness.services.run_resume import resume_thread, sealed_thread
from modules.harness.services.subtask_tool import SubTaskTool, scoped_browser
from modules.harness.services.token_budget import TOKEN_CHARS, TOKEN_COUNTER
from modules.harness.services.tool_layers import tool_layers
from modules.harness.services.tool_middleware import PLAN_TOOL, ApprovalScope, ToolRun, restore_trail
from modules.harness.services.tool_setup import (
    CODE_ENVIRONMENT,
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
                 autonomy: TaskAutonomy | None = None,
                 stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None, members: Any = None,
                 wait_phrases: WaitPhraseSource | None = None) -> None:
        """`autonomy`: görevin onaysız yazmaları (OT O3; yoksa kademe 3'te de her yazma onaya düşer). `stores`:
        kiracı → LangGraph store (görev belleği, OT O4; yoksa bellek araçları verilmez). `wait_phrases`: kurumun
        bekleme ifadeleri (göç 0096); akışlı koşuda araç başlarken durum satırı ve ara cümle (yoksa olay yok)."""
        self._models, self._limits, self._search, self._library = models, limits, search, library
        self._store, self._resolver, self._setup = store, resolver, setup
        self._mcp_directory, self._mcp_tools, self._pending = mcp_directory, mcp_tools, pending
        self._checkpoints, self._harness, self._clock = checkpoints, harness, clock
        self._model_name, self._model_context, self._model_fallback = model_name, model_context, model_fallback
        self._wait_phrases = wait_phrases
        self._calculator, self._autonomy, self._stores = calculator, autonomy, stores
        self._members = members

    async def run(self, ctx: RunContext, assistant: AssistantDefinition, messages: list[dict],  # noqa: C901, PLR0915 DZ2 taban (ADR-094)
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, sink=None,
                  attachments: list[Attachment] | None = None, write: Decision = "deny",
                  action: ApprovalDecision | None = None, depth: int = 0, chain: tuple[str, ...] = (),
                  deadline: float | None = None, scope: ApprovalScope | None = None,
                  result: AgentResult | None = None, *, resuming: bool = False,
                  shared: SharedSessions | None = None, response_format: Any = None) -> AgentResult:
        """Alt asistan çalıştırması (ADR-047, ADR-054; H20 adım 5): `depth` zincirdeki yeri, `chain` üstteki
        asistanlar (döngü), `deadline` zincirin ortak süresi (monotonic), `scope` kökün onay kapsamı (bekleyen işlem
        kaydının anahtarı), `result` biriken sonuç (alt asistan durursa üstü onu okur), `resuming` kök kararla
        sürüyor. Alt asistan üstün aracının içinde iç içe grafik olarak koşar: checkpoint'i ve interrupt'ı kökün
        thread'inde, LangGraph ad alanlarıyla; kendi thread'i ve checkpointer'ı yoktur. `sink`: akış olayları.
        `shared`, `response_format`: alt görev kökün oturumlarını kullanır, tipli sonuç (AM3)."""
        caller, channel, tenant = ctx.caller, ctx.channel, ctx.caller.tenant_id
        timezone, now = await self._clock(tenant)          # kurumun dilimi ve saati (DZ3 A5)
        # Tur sınırı: asistanın kendi değeri (sihirbaz › Davranış, TB1.3), kurum kısıtı tavan
        max_turns = min(assistant.max_tool_calls, await self._limits.get(tenant, Limit.AGENT_MAX_TURNS))
        timeout_s = await self._limits.get(tenant, Limit.TOOL_CALL_TIMEOUT_S)
        result = result if result is not None else AgentResult(answer="")
        nested = depth > 0

        # Bağlam bütçesi (ADR-032): sistem + araç şemaları sabit; kalan bütçeye geçmiş (pencere) ve araç çıktıları
        output_cap = max_tokens or await self._limits.get(tenant, Limit.REQUEST_OUTPUT_TOKENS)
        budget = input_budget(self._model_context(assistant.model), output_cap,
                              await self._limits.get(tenant, Limit.REQUEST_INPUT_TOKENS))
        # Araç kataloğu ve anlamsal seçim (ADR-048): soruya en yakın araçlar verilir, kalanlar `search_tools` ile açılır
        chosen, spare, blocked = await self._setup.mcp_bindings(ctx, assistant,
                                                                allow_write=write != "deny" and assistant.mcp_write
                                                                and not assistant.subtasks,
                                                                question=current_question(messages))
        mcp, result.mcp_tools_dropped = fit_tool_schemas(  # şemalar büyük olabilir; sığmayan araç verilmez
            chosen, budget * await self._limits.get(tenant, Limit.MCP_SCHEMA_BUDGET_PCT) // 100)
        spare = {**spare, **{k: v for k, v in chosen.items() if k not in mcp}}
        if result.mcp_tools_dropped:
            log.info("agent.mcp_tools_trimmed", extra={"dropped": result.mcp_tools_dropped, "kept": len(mcp)})
        code = (shared.code if assistant.code_exec else None) if shared else await self._setup.code_tools(
            ctx, assistant, attachments or [], depth)
        # Tarayıcı (TA): yalnızca kök çalıştırmada; yazma kapalıysa (kanal / kademe) yazan araçlar verilmez
        own_browser = await self._setup.browser_tools(ctx, assistant, write=write != "deny"
                                                      and not assistant.browser_read_only) if depth == 0 else None
        browser = scoped_browser(own_browser, shared, assistant, write)
        toolbox = Toolbox(caller, assistant.tools, collections, self._search, self._library, mcp,
                          self._mcp_tools, assistant.skills, code, calculator=self._calculator, browser=browser,
                          document_chars=await self._limits.get(tenant, Limit.DOCUMENT_RESULT_CHARS))
        web_write = browser is not None and any(n in WEB_WRITE for n in browser.tools())
        delegates = await self._resolver.delegates(tenant, assistant, depth, chain)
        subtasks = assistant.subtasks and depth == 0
        # Bellek (AM5, ADR-086): asistanın ayarıyla; görev koşusunda o görevin notları (koşular arası süreklilik)
        # Uzun işte plan (AM2): asistan ayarıyla her kanalda, kök çalıştırmada (alt asistan plan yazmaz)
        long_memory = await open_memory(ctx, assistant, self._limits, self._stores, lambda text: self._models.embed(
            caller, self._model_name("embedding"), text), self._members) if depth == 0 else None
        plan_on = assistant.planning and depth == 0
        # Katmanlı talimat (docs/19 §3.1): platform kuralları > kurum talimatı > asistanın görevi > ortam
        env = PromptEnvironment(
            today=now().date(), channel=channel, timezone=timezone,
            connections=tuple(dict.fromkeys(Connection(b.connection, b.context) for b in mcp.values())),
            write_tools=tuple(b.tool for b in mcp.values() if b.write and write == "approve"),
            # Onaylı yazma açık ama bu kanalda yazma aracı yok: model nerede yapılabildiğini söylesin (ADR-040)
            write_blocked=assistant.mcp_write and bool(mcp) and write == "deny",
            extra=(("Bu çalıştırma kuru: yazma araçları çağrılabilir ama gerçek sisteme gitmez; sonucu "
                    "\"[kuru çalıştırma]\" etiketiyle gelir. Değişikliğin yapıldığını söyleme.",)
                   if write == "dry_run" and (any(b.write for b in mcp.values()) or web_write) else ()) + (
                (CODE_ENVIRONMENT,) if code is not None else ()) + ((BROWSER_HINT,) if browser is not None else ()) + (
                (READ_ONLY_HINT,) if browser is not None and assistant.browser_read_only else ()) + (
                (VOICE_HINT,) if channel == "voice" else ())
                + (await memory_context(long_memory, messages)),
            # Ulaşılamadı / erişim yok (YT3 K9) ayrı: dokümansız asistanda kaynak koruması yok, uydurmasın diye söylenir
            unreachable=bool(assistant.mcp) and not mcp and blocked != "all", access_blocked=blocked != "none")
        system_prompt = compose(self._harness, await self._store.tenant_instructions(tenant),
                                assistant.system_prompt, env,
                                tuple((k.slug, k.name, k.description) for k in assistant.skills),
                                sealed=assistant.sealed)
        result.harness_version = self._harness.version if self._harness else None
        tool_schemas = toolbox.schemas() + ([delegate_schema(delegates)] if delegates else []) + (
            [subtask_schema(assistant)] if subtasks else []) + (
            [SEARCH_TOOLS_SCHEMA] if spare else []) + (
            long_memory.schemas() if long_memory else [])
        fixed = TOKEN_COUNTER([SystemMessage(system_prompt)], tools=[*tool_schemas])
        room = budget - fixed
        history_cap = await self._limits.get(tenant, Limit.CHAT_HISTORY_TOKENS)
        # Portal konuşmasında özet kipi (AM2): eski geçmiş düşmez, özetlenir; durumsuz kanallarda bugünkü pencere
        summarize_history = ctx.summary is not None and not nested and action is None
        messages, result.history_dropped = fit_history(
            messages, max(0, room if summarize_history else min(history_cap, room)))
        history_count = len(messages) - 1                  # gelen geçmiş (son soru hariç), ekten önce
        if TOKEN_COUNTER(messages) > room:
            raise AppError.shared(Shared.CONTEXT_TOO_LONG, CONTEXT_TOO_LONG_MESSAGE)
        if result.history_dropped:
            log.info("agent.history_windowed", extra={"dropped": result.history_dropped})
        attached = bool(attachments)
        if attachments:
            # Ekler son sorudan önce ayrı ileti: kalan bütçeye (araç çıktılarına pay bırakarak) sığacak kadar
            reserve = await self._limits.get(tenant, Limit.ATTACHMENT_TOOL_RESERVE_TOKENS) \
                if set(assistant.tools) & {"search_documents", "get_document"} else ATTACHMENT_MIN_RESERVE
            available = max(0, room - TOKEN_COUNTER(messages) - reserve) * TOKEN_CHARS
            text, result.attachments_truncated = attachment_message(attachments, available)
            messages = [*messages[:-1], {"role": "user", "content": text}, messages[-1]]
            log.info("agent.attachments", extra={"count": len(attachments), "truncated": result.attachments_truncated})

        def measured(used: int) -> None:
            """Bağlam bütçesi (ADR-032): modele giden girdinin en büyüğü (konuşma + sabit kısım)."""
            result.context_tokens = max(result.context_tokens, used + fixed)

        def grounded() -> bool:
            # Onay turu (ADR-040) dayanaklıdır: model kararın sonucunu anlatır
            return not assistant.require_sources or attached or bool(toolbox.sources) or (
                result.decision is not None) or any(
                step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES
                             or step.tool.startswith(("mcp:", "assistant:", SUB_TASK_STEP)))
                for step in result.steps)

        # Kesintili çalıştırma (ADR-044): onay gereken yazma aracı varsa durum checkpointer'da tutulur
        # Alt asistanlar yazma önerebilir (ADR-054): onay mümkünse bu çalıştırma da durdurulabilir olmalı
        # Arka plan koşusu (DBOS, H20 adım 7b) her zaman checkpointer'lı: işçi düşerse grafik kaldığı yerden sürer
        pausable = (write == "approve" and (any(b.write for b in mcp.values()) or web_write)) or (
            (bool(delegates) or subtasks or assistant.plan_approval) and ctx.approvals_ready
            and channel in ("portal", "api", "embed")) \
            or ctx.durable \
            or ctx.thread is not None or (long_memory is not None and ctx.approvals_ready)
        # Alt asistan kökün checkpointer'ını iç içe grafik olarak kullanır (LangGraph ad alanı): kendi saver'ı yok
        saver = await self._checkpoints(tenant) if pausable and not nested and self._checkpoints is not None \
            else None
        if ctx.thread is not None and not nested and saver is None:
            raise AppError("internal_error", 500, "Thread koşusu checkpointer olmadan yürütülemez")
        # Thread koşusu kendi thread'inde (8a); arka plan koşusunun thread'i koşu kimliği (7b); yoksa geçici
        thread: str | None = scope.thread if nested and scope is not None else (
            (ctx.thread or (str(ctx.run_id) if ctx.durable else str(uuid.uuid4()))) if saver is not None else None)
        # Öneriler kökün thread'ine bağlanır; bu çalıştırmada öneri hakkı tek (paralel çağrılarda ve alt asistanlarda)
        approvals = scope or ApprovalScope(thread or "", "", assistant.slug, [])

        resume: Command | None = None
        if action is not None:
            thread = await resume_thread(self._pending, ctx, assistant, action, saver)
            resume = Command(resume=action.resume())
            approvals.thread = thread                  # kök: öneriler devam edilen thread'e bağlı
        if own_browser is not None:
            own_browser.bind(thread)            # onayla duran koşu sürünce aynı tarayıcı (aynı sayfa) bulunur
        # Kurtarma (DBOS): thread'in son checkpoint'i bu koşununsa grafik oradan sürer; değilse (koşu grafiğe hiç
        # dokunmadan düştü ya da thread'deki önceki koşunun durumu) koşu baştan başlar
        recovered = False
        if ctx.recovering and not nested and saver is not None and thread is not None:
            last = await saver.aget_tuple({"configurable": {"thread_id": thread}})
            recovered = last is not None and last.metadata.get(RUN_KEY) == str(ctx.run_id)
        # Araç katmanları (H20 adım 2): kesişen kaygılar ara katman, yürütme ToolNode'da
        tool_run = ToolRun(assistant, write, toolbox, result, timeout_s, self._limits, approvals, thread=thread,
                           pending=self._pending, directory=self._mcp_directory, hint=self._setup.hint,
                           harness_tools=frozenset({DELEGATE_TOOL, SUB_TASK_TOOL, SEARCH_TOOLS, REMEMBER, RECALL,
                                                    REMEMBER_USER, PROPOSE_MEMORY}),
                           autonomy=self._autonomy,
                           wait=await self._wait_phrases.effective(tenant)
                           if sink is not None and self._wait_phrases is not None else {})
        if action is None and assistant.prefetch_search and "search_documents" in assistant.tools \
                and not resuming and not recovered:
            if sink is not None and (event := tool_run.started_event("search_documents")):   # ön arama da duyurulur
                await sink(event)
            messages = await self._setup.prefetch(toolbox, result, messages, timeout_s,
                                                  str(ctx.run_id) if ctx.run_id else None)
            result.steps[-1] = seal_step(result.steps[-1], sealed=assistant.sealed, hide_tools=assistant.hide_tools)
            if sink is not None:
                last = result.steps[-1]
                await sink({"type": "step", "tool": last.tool, "ok": last.ok, "arguments": last.arguments})

        # Harness (ADR-041): LangChain create_agent döngüsü + Hisar middleware'i
        history = to_langchain(messages)
        if summarize_history:                  # özet kipi (AM2): gelen geçmiş kimlikli, saklı özet başta
            history = with_summary(history, history_count, ctx.summary)
        session = str(ctx.run_id or uuid.uuid4())     # Langfuse: izler koşuya göre (ADR-050)
        model = GatewayChatModel(gateway=self._models, caller=caller, model_name=self._model_name(assistant.model),
                                 temperature=assistant.temperature, max_tokens=max_tokens,
                                 tags_metadata=[f"t:{tenant}:{agent_id(assistant.slug)}"],   # ADR-018 etiketi
                                 session_id=session,
                                 # LiteLLM'in son kullanıcı kimliği tüm sistemde ortak: kiracı önekiyle (8d)
                                 end_user=f"t:{tenant}:{ctx.end_user}" if ctx.end_user else None)
        fallback_name = self._model_fallback(assistant.model) if await self._limits.get(
            tenant, Limit.AGENT_FALLBACK_ENABLED) else None
        fallback = model.model_copy(update={"model_name": fallback_name}) if fallback_name else None
        # Yedekteki araçlar çerçeveye kayıtlı (search_tools açınca çağrılır) ama izin listesinde değil: model görmez
        hidden = [{"type": "function", "function": {
            "name": n, "description": f"[{b.connection}] {b.description}"[:1000], "parameters": b.schema}}
            for n, b in spare.items()]
        allowed = [x["function"]["name"] for x in tool_schemas] + ([PLAN_TOOL] if plan_on else [])
        middleware = HisarMiddleware(allowed=allowed, max_turns=max_turns,
                                     on_response=partial(add_usage, result),
                                     retries=await self._limits.get(tenant, Limit.AGENT_EMPTY_RETRIES),
                                     fallback=fallback, on_event=partial(trace_event, result),
                                     proposed=lambda: result.pending_action is not None, now=now)

        def execute(name: str, *, confirmed: bool = False):
            async def call(args: dict) -> str:
                return await toolbox.run(name, args, confirmed=confirmed)
            return call
        tools = {x["function"]["name"]: hisar_tool(x, execute(x["function"]["name"]))
                 for x in tool_schemas + hidden}
        if delegates:
            tools[DELEGATE_TOOL] = delegate_tool(tools[DELEGATE_TOOL].metadata["openai"], DelegateTool(
                ctx, tool_run, delegates, self._resolver, self._limits, self.run,
                saver is not None or (nested and thread is not None), depth, chain, deadline,
                resuming or action is not None or recovered))
        if subtasks:
            tools[SUB_TASK_TOOL] = delegate_tool(tools[SUB_TASK_TOOL].metadata["openai"], SubTaskTool(
                ctx, tool_run, collections, self._resolver, self._limits, self.run,
                saver is not None, chain, deadline, resuming or action is not None or recovered,
                SharedSessions(code, own_browser)), subtask=True)
        if spare:
            tools[SEARCH_TOOLS] = SearchTool(ctx, tool_run, self._setup, spare).as_tool(SEARCH_TOOLS_SCHEMA)
        if long_memory is not None:
            long_memory.add_step = tool_run.add_step
            tools.update({n: hisar_tool(schema, call) for n, (schema, call) in long_memory.tools().items()})
        layers = tool_layers(tool_run, lambda name: hisar_tool(tools[name].metadata["openai"], execute(name,
                                                                                                       confirmed=True)))
        # Bağlam özeti (AM2): bütçe aşılmadan önce eski kısım özetlenir (portal konuşmasında geçmiş eşiğiyle)
        summary = await summary_layer(model, self._limits, tenant, room, history_cap if summarize_history else None)
        pages = await page_cleanup(self._limits, tenant, tools) if browser is not None else None
        agent = build_agent(model, list(tools.values()), system_prompt, [
            middleware, *([summary] if summary else []), context_budget(room, measured, pages),
            *plan_layer(enabled=plan_on),
            *await limit_layer(self._limits, tenant, shared, allowed, browser), *layers],
            checkpointer=saver, context_schema=RunContext, response_format=response_format)
        config: dict = {"recursion_limit": recursion_limit(agent, max_turns)}
        if saver is not None:                  # kök: kendi thread'i; alt asistan kökünkini iç içe kullanır
            config["configurable"] = {"thread_id": thread}
            if ctx.run_id is not None:         # checkpoint'in hangi koşuya ait olduğu (kurtarma)
                config["metadata"] = {RUN_KEY: str(ctx.run_id)}
            if ctx.thread is not None:         # thread'in durumu kalıcı: saklama işi süpürmez (H20 adım 8a)
                config.setdefault("metadata", {})[THREAD_KEY] = True
            # Mühürlü ajan koştuysa thread'in durumu dışarı içeriksiz (MP D3); işaret thread'de kalır: sonraki
            # mühürsüz koşunun checkpoint'i de öncekilerin araç iletilerini taşır
            if assistant.sealed or (ctx.thread is not None and await sealed_thread(saver, thread)):
                config.setdefault("metadata", {})[SEALED_KEY] = True
        graph_input: Any = resume if resume is not None else {"messages": history}
        snapshot = await reopened(agent, config, toolbox, spare, resumed=resume is not None or recovered)
        if recovered and snapshot is not None:
            # Karar uygulanmadan düştüyse onay hâlâ bekliyor: karar yeniden verilir; yoksa son süper adımdan sürer
            graph_input = resume if resume is not None and snapshot.interrupts else None
            if action is None:     # ilk çalıştırma: düşmeden önceki adımlar ve kaynaklar araç iletilerinden
                restore_trail(snapshot.values.get("messages") or [], result, toolbox, str(ctx.run_id))
        try:
            if sink is None:
                final = await agent.ainvoke(graph_input, config=config, context=ctx)
            else:
                final = {}
                async for mode, payload in agent.astream(graph_input, config=config, context=ctx,
                                                         stream_mode=["messages", "values", "custom"]):
                    if mode == "values":
                        final = payload
                        continue
                    if mode == "custom":                 # araç adımı (tool_middleware, get_stream_writer)
                        await sink(payload)
                        continue
                    chunk, meta = payload
                    if (meta or {}).get("lc_source") == "summarization":    # özet çağrısı kullanıcıya akmaz (AM2)
                        continue
                    # Kaynak koruması devreye girecekse (dayanak yok) metin akıtılmaz: yerine sabit cevap gelir.
                    # Mühürlü ajanda hiç akıtılmaz: cevap kanarya denetiminden sonra tek parça gider (MP adım 5)
                    if isinstance(chunk, AIMessageChunk) and isinstance(chunk.content, str) and chunk.content \
                            and not assistant.canary and grounded():
                        await sink({"type": "delta", "text": chunk.content})
        finally:
            if own_browser is not None:     # koşu bitince kapanır; onayda durduysa karar gelene kadar açık kalır
                await own_browser.finish(keep=result.pending_action is not None)
            if code is not None and shared is None:   # oturum her durumda kapanır; çıktılar teslim edilir
                result.files = await code.finish(self._setup.saver(ctx, assistant),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_FILES_MAX),
                                                 await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_MAX_BYTES))
                result.sandbox = code.isolation
        if summarize_history:
            result.summary, result.summary_covered = new_summary(final.get("messages") or [], history_count)
        result.fallback_used = isinstance(final, dict) and bool(final.get("hisar_fallback"))   # son durumdan (Ç3)
        last = (final.get("messages") or [None])[-1]
        answer = last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""
        result.structured = final.get("structured_response")
        answer = getattr(result.structured, "summary", None) or answer
        if saver is not None and thread is not None:
            if result.pending_action is not None:
                # Onayda durdu: durum karar ya da süre dolana kadar saklanır (süpürücü siler)
                answer = answer.strip() or AWAITING_APPROVAL
            elif ctx.thread is None:
                await saver.adelete_thread(thread)           # kesintisiz bitti: durum tutulmaz (thread'inki kalır)
        result = await finish_answer(result, answer, assistant, toolbox.sources, collections, attached=attached,
                                     caller=caller,
                                     library=self._library)
        if result.guarded and saver is not None and ctx.thread is not None and isinstance(last, AIMessage):
            # Thread'in durumu da sızan metni taşımasın: aynı ileti kimliğiyle sabit cevap (LangGraph add_messages)
            await agent.aupdate_state(config, {"messages": [AIMessage(content=result.answer, id=last.id)]})
        return result

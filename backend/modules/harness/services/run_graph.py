"""Koşunun grafiği (harness, ADR-041): create_agent döngüsü + Hisar ara katmanları, araçlar, çalıştırma ve oturum
kapatma. Hazırlık `run_prepare.py`'de, kesintili çalıştırma ve bitiş `run_resume.py`'de."""
from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import replace
from functools import partial
from typing import Any

from hisar_core.limits import Limit
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.assistant import agent_id
from modules.harness.domain.context import READ_TOOL_RESULT
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.plan import PLAN_TOOL, required_rows
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_timeline import add_code_files
from modules.harness.domain.run_trail import RUN_KEY, SEALED_KEY, THREAD_KEY
from modules.harness.domain.subtask import SUB_TASK_TOOL, SharedSessions
from modules.harness.ports import ModelGateway, TenantLimits
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.context_summary import summary_layer, with_summary
from modules.harness.services.gateway_model import GatewayChatModel, to_langchain
from modules.harness.services.harness import (
    build_agent,
    context_budget,
    delegate_tool,
    hisar_tool,
    tool_schema,
    turn_layers,
    with_fallback,
)
from modules.harness.services.harness_tools import (
    CURRENT_TIME,
    DelegateTool,
    SearchTool,
    clock_tool,
    read_tool,
    reopened,
)
from modules.harness.services.image_layer import ImageLayer
from modules.harness.services.plan_tool import PlanGate, PlanTool
from modules.harness.services.plan_view import run_start
from modules.harness.services.planner import Planner
from modules.harness.services.reasoning import supported_reasoning
from modules.harness.services.run_layers import (
    RunState,
    Sink,
    durable_writes,
    execute_tool,
    limit_layer,
    page_cleanup,
    recursion_limit,
    stream_graph,
)
from modules.harness.services.run_result import add_usage, trace_event
from modules.harness.services.run_resume import graph_input, sealed_thread
from modules.harness.services.subtask_tool import SubTaskRunner, SubTaskTool
from modules.harness.services.token_budget import ResultClearing
from modules.harness.services.tool_layers import tool_layers
from modules.harness.services.tool_results import ToolResultStore
from modules.harness.services.tool_setup import DELEGATE_TOOL, SEARCH_TOOLS, SEARCH_TOOLS_SCHEMA, ToolSetup
from modules.harness.services.tool_trace import RefusedCalls, restore_trail
from modules.inference.contract import ReasoningEffort, ReasoningSpec, SamplingParam, VisionSpec, clean_sampling
from modules.studio.contract import PlanMode

log = logging.getLogger("hisar.agent")

Run = Callable[..., Awaitable[AgentResult]]     # motorun `run`'ı: alt asistan ve alt görev aynı yoldan (Ç4)


class RunGraph:
    def __init__(self, *, models: ModelGateway, limits: TenantLimits, setup: ToolSetup, resolver: AssistantResolver,
                 model_name: Callable[[str], str], model_fallback: Callable[[str], str | None], run: Run,
                 model_sampling: Callable[[str], Sequence[SamplingParam]],
                 model_reasoning: Callable[[str], ReasoningSpec | None],
                 model_vision: Callable[[str], VisionSpec | None],
                 fallback_vision: Callable[[str], VisionSpec | None]) -> None:
        """`model_sampling`: rol → modelin bugünkü örnekleme şeması (models.toml `sampling`, MAY).
        `model_reasoning`: rol → modelin bugünkü düşünme yeteneği (models.toml `reasoning`, RE; yoksa None).
        `model_vision`: rol → resim girdisi; `fallback_vision`: yedek modelin adı → onun resim girdisi (GR)."""
        self._models, self._limits, self._setup, self._resolver = models, limits, setup, resolver
        self._model_name, self._model_fallback, self._run = model_name, model_fallback, run
        self._model_sampling, self._model_reasoning = model_sampling, model_reasoning
        self._model_vision, self._fallback_vision = model_vision, fallback_vision

    async def graph(self, r: RunState) -> tuple[Any, dict[str, Any]]:
        """Harness (ADR-041): create_agent döngüsü + Hisar ara katmanları, araçlar, çerçeve yapılandırması."""
        ctx, assistant, tenant = r.ctx, r.assistant, r.ctx.caller.tenant_id
        r.model = GatewayChatModel(gateway=self._models, caller=replace(ctx.caller, guard=assistant.guard),
                                   model_name=self._model_name(assistant.model), temperature=assistant.temperature,
                                   max_tokens=r.max_tokens, model_kwargs=self.sampling(assistant.model,
                                                                                       assistant.sampling),
                                   # Düşünme seviyesi yalnızca ana koşuda ve planlayıcıda (RE)
                                   reasoning_effort=self.reasoning(assistant.model, assistant.reasoning_effort),
                                   images=self._model_vision(assistant.model) is not None,
                                   tags_metadata=[f"t:{tenant}:{agent_id(assistant.slug)}"],   # ADR-018 etiketi
                                   session_id=str(ctx.run_id or uuid.uuid4()),     # Langfuse: izler koşuya göre
                                   # LiteLLM'in son kullanıcı kimliği tüm sistemde ortak: kiracı önekiyle (8d)
                                   end_user=f"t:{tenant}:{ctx.end_user}" if ctx.end_user else None)
        fallback_name = self._model_fallback(assistant.model) if await self._limits.get(
            tenant, Limit.AGENT_FALLBACK_ENABLED) else None
        allowed = [x["function"]["name"] for x in r.tool_schemas]
        # Ana koşu dışındaki çağrılar düşünmesiz (RE): özet ve yedek seviye göndermez, sunucu varsayılanı (kapalı)
        plain = r.model.model_copy(update={"reasoning_effort": None, "images": False})
        note = partial(trace_event, r.result)
        turn = turn_layers(allowed=allowed, max_turns=r.max_turns, on_response=partial(add_usage, r.result),
                           retries=await self._limits.get(tenant, Limit.AGENT_EMPTY_RETRIES), on_event=note)
        # Yedek başka model olabilir: gelişmiş değerler gitmez, kendi önerisi ve kendi resim yeteneğiyle (MAY, GR).
        # `r.model` çıplak kalır: özet ve planlayıcı onun kopyasıyla koşar
        model = r.model if fallback_name is None else with_fallback(r.model, plain.model_copy(update={
            "model_name": fallback_name, "model_kwargs": {},
            "images": self._fallback_vision(fallback_name) is not None}), self._models.outages, note)
        # Koşunun alt koşu yuvası: alt asistan ve alt görev aynı semaforu paylaşır (toplam delegate_parallel_max);
        # kurumun kapısından yer almaz (ADR-087). Alt asistanın kendi alt koşuları kendi seviyesinde.
        slots = asyncio.Semaphore(max(1, await self._limits.get(tenant, Limit.DELEGATE_PARALLEL_MAX))) if (
            r.delegates or r.subtasks or r.plan_on) else None
        tools = self.tools(r, slots)
        layers = tool_layers(r.tool_run, lambda name: hisar_tool(tool_schema(tools[name]),
                                                                 execute_tool(r.toolbox, name, confirmed=True)))
        # Bağlam özeti (AM2): bütçe aşılmadan önce eski kısım özetlenir (portal konuşmasında geçmiş eşiğiyle)
        # Ön aramalı turda kalan kısım en az soru + ön arama: soru özete girmez (KSD2 K1)
        summary, threshold, keep = await summary_layer(plain, self._limits, tenant, r.room,
                                                       r.history_cap if r.summarize_history else None,
                                                       keep_pct=assistant.context_keep_pct, turn_tokens=r.turn_tokens)
        # Toplu kesme (BG): kademe özetin etkin eşiğinden; özet yoksa kademe yok (sığacak kadar)
        step = r.room - threshold if summary else 0
        pages = await page_cleanup(self._limits, tenant, tools) if r.browser is not None else None
        # Kayıpsız araç çıktısı (BG): okuma aracı varsa özetin sileceği çıktıların kopyası, özetten önce
        store = [ToolResultStore()] if READ_TOOL_RESULT in tools else []
        # Önce kayıpsız temizleme, sonra özet (BGD sürüm 5): kopya varken, özetin eşiğinde, kalan kısmına kadar
        clearing = [ResultClearing(threshold, keep)] if store and summary else []
        agent = build_agent(model, list(tools.values()), r.system_prompt, [
            *turn, *store, *clearing, *([summary] if summary else []),
            context_budget(r.room, r.measured, pages, step),
            *await self.plan_gate(r),
            RefusedCalls(r.tool_run, tools), *await limit_layer(self._limits, tenant, r.sub.shared, allowed, r.browser),
            # Resim (GR): yalnızca kök koşunun ana model çağrısında, model çağıran katmanların en içinde
            *([ImageLayer()] if r.sub.depth == 0 and ctx.images is not None else []), *layers],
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

    async def plan_gate(self, r: RunState) -> list[Any]:
        """Plan kancası (PY): "Her zaman" ya da zorunlu iş akışı satırı → turun ilk çağrısı plan; "Gerektiğinde" →
        kurumun `plan_escalate_after_calls` değerinde plana yükseltme (0 = kapalı)."""
        if not r.plan_on:
            return []
        always = r.assistant.plan_mode == PlanMode.ALWAYS or bool(required_rows(r.assistant.workflow))
        return [PlanGate(always=always, escalate_after=await self._limits.get(
            r.ctx.caller.tenant_id, Limit.PLAN_ESCALATE_AFTER_CALLS))]

    def sampling(self, role: str, values: Mapping[str, float]) -> dict[str, float | int]:
        """Asistanın gelişmiş değerleri rolün bugünkü şemasıyla (MAY): model değiştiyse şemada olmayan ya da aralık
        dışı değer gönderilmez, koşu sürer (kayıtta katı denetim studio'da). Düşen yalnızca adıyla loglanır."""
        kept, dropped = clean_sampling(values, self._model_sampling(role))
        if dropped:
            log.info("agent.sampling_dropped", extra={"role": role, "names": list(dropped)})
        return kept

    def reasoning(self, role: str, effort: ReasoningEffort | None) -> ReasoningEffort | None:
        """Asistanın düşünme seviyesi rolün bugünkü listesiyle (RE); listede olmayan gönderilmez, koşu sürer."""
        return supported_reasoning(self._model_reasoning, role, effort)

    def tools(self, r: RunState, slots: asyncio.Semaphore | None) -> dict[str, Any]:
        """Kutunun ve yedekteki (izin listesinde değil, model görmez) araçlar, alt asistan, alt görev, arama, bellek."""
        ctx, sub, durable = r.ctx, r.sub, r.sub.resuming or r.resumed or r.recovered
        hidden = [{"type": "function", "function": {
            "name": n, "description": f"[{b.connection}] {b.description}"[:1000], "parameters": b.schema}}
            for n, b in r.spare.items()]
        tools = {x["function"]["name"]: hisar_tool(x, execute_tool(r.toolbox, x["function"]["name"]))
                 for x in r.tool_schemas + hidden}
        if r.delegates and slots is not None:
            tools[DELEGATE_TOOL] = delegate_tool(tool_schema(tools[DELEGATE_TOOL]), DelegateTool(
                ctx, r.tool_run, r.delegates, self._resolver, self._limits, self._run,
                r.saver is not None or (sub.depth > 0 and r.thread is not None), sub.depth, sub.chain, sub.deadline,
                slots, durable, r.files))
        runner = SubTaskRunner(ctx, r.tool_run, r.collections, self._resolver, self._limits, self._run,
                               r.saver is not None, sub.chain, sub.deadline, durable,
                               SharedSessions(r.code, r.own_browser), slots, r.files) if slots is not None else None
        if r.subtasks and runner is not None:
            tools[SUB_TASK_TOOL] = delegate_tool(tool_schema(tools[SUB_TASK_TOOL]), SubTaskTool(runner), subtask=True)
        if r.plan_on and runner is not None:         # planlayıcı ve gözden geçirici `strong` rolüyle (PY)
            # Planlayıcı düşünür: asistanın seviyesi `strong` rolünün listesiyle (RE)
            planner = Planner(r.model.model_copy(update={
                "model_name": self._model_name("strong"), "model_kwargs": {}, "images": False,
                "reasoning_effort": self.reasoning("strong", r.assistant.reasoning_effort)}), r.result)
            tools[PLAN_TOOL] = PlanTool(r, runner, planner, self._limits).as_tool()
        if r.spare:
            tools[SEARCH_TOOLS] = SearchTool(ctx, r.tool_run, self._setup, r.spare).as_tool(SEARCH_TOOLS_SCHEMA)
        if READ_TOOL_RESULT in tools:
            tools[READ_TOOL_RESULT] = read_tool(r.tool_run)
        if CURRENT_TIME in tools:
            tools[CURRENT_TIME] = clock_tool(r.tool_run, r.now, r.timezone)
        if r.long_memory is not None:
            r.long_memory.add_step = r.tool_run.add_step
            tools.update({n: hisar_tool(schema, call) for n, (schema, call) in r.long_memory.tools().items()})
        return tools

    async def invoke(self, r: RunState, agent: Any, config: dict[str, Any], messages: list[dict[str, Any]],
                     action: ApprovalDecision | None, sink: Sink | None) -> dict[str, Any]:
        """Grafiği koşturur (akışlıysa olaylarla); koşu bitince tarayıcı ve kod oturumu kapanır, çıktılar teslim."""
        history = to_langchain(messages)
        if r.summarize_history:                # özet kipi (AM2): gelen geçmiş kimlikli, saklı özet başta
            history = with_summary(history, r.history_count, r.ctx.summary)
        snapshot = await reopened(agent, config, r.toolbox, r.spare, resumed=action is not None or r.recovered)
        given = await graph_input(r, snapshot, history, action)
        if r.recovered and given is None and snapshot is not None:
            # Düşmeden önceki adımlar ve kaynaklar araç iletilerinden, teslim edilmiş dosyalar kayıttan
            restore_trail(snapshot.values.get("messages") or [], r.result, r.toolbox, r.trail,
                          str(r.ctx.run_id))
            r.result.files.extend(saved := await self._setup.run_files(r.ctx))
            r.files.add(len(saved))
        r.run_start = partial(run_start, agent, config, [] if r.resumed else history)
        try:
            if sink is None:
                return await agent.ainvoke(given, config=config, context=r.ctx, **durable_writes(r))
            return await stream_graph(r, agent, given, config, sink)
        finally:
            await self.close_sessions(r)

    async def close_sessions(self, r: RunState) -> None:
        code = r.code if r.sub.shared is None else None        # alt görev kökün alanını kullanır; kapanış kökte
        try:
            if r.own_browser is not None:     # koşu bitince kapanır; onayda durduysa karar gelene kadar açık kalır
                await r.own_browser.finish(keep=r.result.pending_action is not None)
            if code is not None:
                tenant = r.ctx.caller.tenant_id
                # Sınır koşu toplamı (`FileQuota`, kök ve alt koşular ortak): kod çıktısı kalan yer kadar teslim edilir
                room = r.files.room(await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_FILES_MAX))
                delivered = await code.deliver(self._setup.saver(r.ctx, r.assistant), room,
                                               await self._limits.get(tenant, Limit.SANDBOX_OUTPUT_MAX_BYTES))
                r.files.add(len(delivered))
                r.result.files.extend(delivered)
                ran = add_code_files(r.result.trace, delivered)
                if ran and r.trail.details is not None:
                    r.trail.details.add_files(ran, (f.name for f in delivered))
                r.result.sandbox = code.isolation
        finally:
            if code is not None:              # teslim kesilse de (istemci koptu) alan kaydedilir ve kapanır (CAK)
                await code.close()

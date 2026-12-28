"""Ajan motoru (docs/07, H20 adım 3): bir asistan çalıştırması — araçlar, katmanlı talimat, bağlam bütçesi, harness
(LangChain `create_agent`, ADR-041) ve sonuç. Portal, API, gömme, değerlendirme, önizleme ve alt asistan aynı yoldan
geçer (Ç4); farklar `RunContext` ve ara katman yapılandırmasında.

Aşama sırası burada; hazırlık (araç seçimi, talimat, bağlam bütçesi, ön arama) `run_prepare.py`, grafik ve
çalıştırma `run_graph.py`, kesintili çalıştırma ve bitiş `run_resume.py`. Model çağrısı ModelGateway portundan
(GatewayChatModel), müşterinin anahtarıyla (ADR-009).
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from langgraph.errors import NodeCancelledError

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.contract import Channel
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.attachments import Attachment
from modules.harness.domain.context import input_budget
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.policy import Decision
from modules.harness.domain.prompt import HarnessPrompt, TenantClock
from modules.harness.domain.run_context import RunContext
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
from modules.harness.services.long_memory import open_memory
from modules.harness.services.retrieval_router import RetrievalRouter
from modules.harness.services.run_graph import RunGraph
from modules.harness.services.run_layers import RunState, Sink
from modules.harness.services.run_prepare import RunPreparation
from modules.harness.services.run_result import after_write
from modules.harness.services.run_resume import checkpoint, finish
from modules.harness.services.tool_middleware import ROOT, SubRun
from modules.harness.services.tool_setup import ToolSetup
from modules.inference.contract import ReasoningSpec, SamplingParam, VisionSpec
from modules.studio.contract import WaitPhraseSource

log = logging.getLogger("hisar.agent")


class AgentEngine:
    def __init__(self, *, models: ModelGateway, limits: TenantLimits, search: SearchGateway, library: Library,
                 store: AssistantCatalog, resolver: AssistantResolver, setup: ToolSetup,
                 mcp_directory: ToolCatalog | None, mcp_tools: McpTools | None, pending: PendingActions | None,
                 checkpoints: Callable[[uuid.UUID], Awaitable[Any]] | None, harness: HarnessPrompt | None,
                 clock: TenantClock, model_name: Callable[[str], str], model_context: Callable[[str], int],
                 model_fallback: Callable[[str], str | None], model_sampling: Callable[[str], Sequence[SamplingParam]],
                 model_reasoning: Callable[[str], ReasoningSpec | None],
                 model_vision: Callable[[str], VisionSpec | None],
                 fallback_vision: Callable[[str], VisionSpec | None], calculator: Calculator | None,
                 autonomy: TaskAutonomy | None = None, stores: Callable[[uuid.UUID], Awaitable[Any]] | None = None,
                 members: Callable[[Any, str], Awaitable[bool]] | None = None,
                 wait_phrases: WaitPhraseSource | None = None) -> None:
        """`autonomy`: görevin onaysız yazmaları (OT O3; yoksa kademe 3'te de her yazma onaya düşer). `stores`:
        kiracı → LangGraph store (görev belleği, OT O4; yoksa bellek araçları verilmez). `wait_phrases`: kurumun
        bekleme ifadeleri (göç 0096); akışlı koşuda araç başlarken durum satırı ve ara cümle (yoksa olay yok)."""
        self._models, self._limits, self._library, self._pending = models, limits, library, pending
        self._checkpoints, self._clock = checkpoints, clock
        self._model_name, self._model_context = model_name, model_context
        self._stores, self._members, self._directory = stores, members, mcp_directory
        self._router = RetrievalRouter(models, limits, model_name)      # arama kipi (RM) ve koruma ön kontrolü (AKK)
        self._prepare = RunPreparation(
            limits=limits, setup=setup, search=search, library=library, mcp_tools=mcp_tools, calculator=calculator,
            resolver=resolver, store=store, harness=harness, router=self._router,
            wait_phrases=wait_phrases, pending=pending, mcp_directory=mcp_directory, autonomy=autonomy)
        self._graph = RunGraph(models=models, limits=limits, setup=setup, resolver=resolver, model_name=model_name,
                               model_fallback=model_fallback, run=self.run, model_sampling=model_sampling,
                               model_reasoning=model_reasoning, model_vision=model_vision,
                               fallback_vision=fallback_vision)

    async def run(self, ctx: RunContext, assistant: AssistantDefinition, messages: list[dict[str, Any]],
                  collections: tuple[uuid.UUID, ...], max_tokens: int | None, *, sink: Sink | None = None,
                  attachments: list[Attachment] | None = None, write: Decision = "deny",
                  action: ApprovalDecision | None = None, sub: SubRun = ROOT) -> AgentResult:
        """Bir çalıştırma (kök ya da alt asistan, ADR-047, ADR-054; H20 adım 5). Alt asistan üstün aracının içinde iç
        içe grafik olarak koşar: checkpoint'i ve interrupt'ı kökün thread'inde, LangGraph ad alanlarıyla; kendi
        thread'i ve checkpointer'ı yoktur (`sub`). `sink`: akış olayları."""
        r = await self._start(ctx, assistant, collections, max_tokens, write, sub)
        try:
            return await self._run(r, messages, collections, sink, attachments, action)
        except NodeCancelledError:
            raise                                        # süreç kapanıyor: arka plan koşusunu DBOS kurtarır
        except Exception as exc:
            if sub.depth or not (r.result.executed_write or r.result.unknown_write):
                raise
            if ctx.durable and not isinstance(exc, AppError):    # HTTP yanıtı yok: ortak işleyici loglamaz
                log.exception("agent.run_failed")
            raise after_write(exc, r.result) from exc

    async def _run(self, r: RunState, messages: list[dict[str, Any]], collections: tuple[uuid.UUID, ...],
                   sink: Sink | None, attachments: list[Attachment] | None,
                   action: ApprovalDecision | None) -> AgentResult:
        ctx, assistant, sub = r.ctx, r.assistant, r.sub
        await self._prepare.select_tools(r, messages, attachments)
        r.long_memory = await open_memory(ctx, assistant, self._limits, self._stores, lambda text: self._models.embed(
            ctx.caller, self._model_name("embedding"), text), self._members) if sub.depth == 0 else None
        # Planla-yürüt (PY): kök çalıştırmada, ses kanalında yok (telefon dahil); alt görevde plan aracı yok
        r.plan_on = assistant.plans and sub.depth == 0 and ctx.channel != Channel.VOICE
        await self._prepare.prompt(r, messages)
        messages = await self._prepare.fit_context(r, messages, attachments, action)
        await checkpoint(r, action, self._checkpoints, self._pending, self._directory)
        messages = await self._prepare.prefetch(r, messages, action, sink)
        agent, config = await self._graph.graph(r)
        final = await self._graph.invoke(r, agent, config, messages, action, sink)
        r.needs_documents = await self._router.needs_documents(r, messages)     # koruma ön kontrolü (AKK)
        return await finish(r, agent, config, final, self._library)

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
                        budget, sub.result if sub.result is not None else AgentResult(answer=""),
                        files=sub.files if sub.files is not None else FileQuota())

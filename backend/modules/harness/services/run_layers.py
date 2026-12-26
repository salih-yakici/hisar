"""Koşunun çerçeve ara katmanları (AM): koşu başına araç çağrısı ve tarayıcı adımı sınırı. Mekanizma
LangChain'in (ara katman kancaları, durum şeması). Motorun adımları arasında paylaşılan koşu durumu (`RunState`),
akış döngüsü ve ortam ipuçları da burada (engine.py)."""
from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, NotRequired

from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ClearToolUsesEdit,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langgraph.runtime import Runtime

from hisar_core.limits import Limit
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.browser import HINT as BROWSER_HINT
from modules.harness.domain.browser import PAGE_CLEARED, READ_ONLY_HINT, SCHEMAS
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.grounding import undecided, ungrounded
from modules.harness.domain.plan import PLAN_TOOL
from modules.harness.domain.policy import Decision
from modules.harness.domain.prompt import VOICE_HINT
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.wait import GENERAL_WAIT
from modules.harness.services.harness import Layer
from modules.harness.services.plan_view import RunStart
from modules.harness.services.tool_middleware import SubRun
from modules.harness.services.tool_setup import CODE_ENVIRONMENT
from modules.harness.services.toolbox import McpBinding, Toolbox


def recursion_limit(agent: Any, max_turns: int) -> int:
    """Çerçevenin adım sınırı tur sınırından önce kesmesin: her ara katman turda bir düğüm geçer (araç başına sınır,
    araç sayısı kadar katman). Çift sayı: modelin düzeltme için yeniden denediği turlar ve kapanış payı."""
    return 2 * len(agent.nodes) * (max_turns + 2)


async def page_cleanup(limits: Any, tenant: Any, tools: Iterable[str]) -> ClearToolUsesEdit:
    """Sayfa ağacı her model çağrısında yeniden gider: eşik aşılınca eski tarayıcı sonuçları silinir, son üç araç
    kalır."""
    return ClearToolUsesEdit(trigger=await limits.get(tenant, Limit.BROWSER_HISTORY_TOKENS),
                             exclude_tools=[n for n in tools if n not in SCHEMAS], placeholder=PAGE_CLEARED)


async def limit_layer(limits: Any, tenant: Any, shared: Any, tools: Sequence[str],
                      browser: Any = None) -> list[Layer]:
    """Tur sınırı aynı turdaki paralel çağrıları saymaz; koşu sınırını aşan çağrı reddedilir, model cevap verir.
    `shared`: alt görevse kökün oturumları; hakkı koşunun kalanıdır. Araç başına sınır aynı aracın döngüsünü tur
    sınırından önce keser; plan aracı sayılmaz (adımları koşunun toplamına girer). `browser`: bu çalıştırmanın tarayıcı
    görünümü; verilmişse koşu başına tarayıcı adımı (`BrowserStepLimit`)."""
    left = shared.calls_left if shared is not None else None
    most = left if left is not None else await limits.get(tenant, Limit.AGENT_TOOL_CALLS_PER_RUN)
    each = await limits.get(tenant, Limit.AGENT_CALLS_PER_TOOL)
    steps = [BrowserStepLimit(browser.tools(), await limits.get(tenant, Limit.BROWSER_STEPS_PER_RUN))] \
        if browser is not None else []
    return [*([ToolCallLimitMiddleware(run_limit=most)] if most else []),
            *([ToolCallLimitMiddleware(tool_name=name, run_limit=each) for name in tools if name != PLAN_TOOL]
              if each else []), *steps]


class BrowserState(AgentState):
    """Tarayıcı adım sayacı (TA; DZ3 A4, Ç3): nesnede değil durumda, onaydan devamda korunur."""
    hisar_browser_steps: NotRequired[int]


class BrowserStepLimit(AgentMiddleware):
    """Koşu başına tarayıcı adımı (`browser_steps_per_run`, TA). Çerçevenin `ToolCallLimitMiddleware`'i araç başına ya
    da tüm araçlar için sayar; tarayıcı araçlarının toplamı için aynı kanca (`after_model`): model turundan sonra
    sayılır, sınırı aşan çağrıya yürütülmeden hata iletisi döner, model elindekiyle sürer. Alt görev kendi grafiğinde
    kendi sayacıyla koşar (toplamı koşunun araç çağrısı sınırı tutar)."""
    state_schema = BrowserState

    def __init__(self, tools: Iterable[str], steps_max: int) -> None:
        super().__init__()
        self._tools, self._max = frozenset(tools), steps_max

    async def abefore_agent(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        """Yeni girdiyle başlayan koşu: thread'in önceki koşusunun adımları sayılmaz (devamda düğüm çalışmaz)."""
        return {"hisar_browser_steps": 0}

    async def aafter_model(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        last = next((m for m in reversed(state["messages"]) if isinstance(m, AIMessage)), None)
        calls = [c for c in (last.tool_calls if last is not None else []) if c["name"] in self._tools]
        if not calls:
            return None
        used: int = state.get("hisar_browser_steps") or 0
        blocked: list[ToolMessage] = []
        for call in calls:
            if used >= self._max:
                blocked.append(ToolMessage(
                    content=f"Araç başarısız: Bu koşuda tarayıcı adım sınırı doldu ({self._max}); bulduklarınla cevap "
                            "ver", tool_call_id=call["id"], name=call["name"], status="error"))
            else:
                used += 1
        return {"hisar_browser_steps": used, **({"messages": blocked} if blocked else {})}


DRY_RUN_HINT = ("Bu çalıştırma kuru: yazma araçları çağrılabilir ama gerçek sisteme gitmez; sonucu "
                "\"[kuru çalıştırma]\" etiketiyle gelir. Değişikliğin yapıldığını söyleme.")
Sink = Callable[[dict[str, Any]], Awaitable[None]]          # akış olayları (agent_runner kuyruğu)
# Burada, retrieval_router'da değil: o modül RunState için bunu içe aktarır (tersi döngüsel içe aktarma olurdu)
ROUTER_SOURCE = "retrieval_router"          # arama kipi ön kararı (RM): çağrının akış işareti, kullanıcıya akmaz
QUIET_SOURCES = ("summarization", ROUTER_SOURCE)             # özet (AM2, çerçevenin işareti) ve ön karar


@dataclass
class RunState:
    """Bir çalıştırmanın adımlar arasında paylaşılan durumu (kurulum, araçlar, talimat, bağlam, checkpoint)."""
    ctx: RunContext
    assistant: AssistantDefinition
    collections: tuple[uuid.UUID, ...]
    max_tokens: int | None
    write: Decision
    sub: SubRun
    timezone: str
    now: Callable[[], datetime]
    max_turns: int
    timeout_s: int
    budget: int
    result: AgentResult
    mcp: dict[str, McpBinding] = field(default_factory=dict[str, McpBinding])
    spare: dict[str, McpBinding] = field(default_factory=dict[str, McpBinding])
    blocked: str = "none"
    code: Any = None
    own_browser: Any = None
    browser: Any = None
    toolbox: Any = None
    web_write: bool = False
    delegates: dict[str, str] = field(default_factory=dict[str, str])
    subtasks: bool = False
    long_memory: Any = None
    plan_on: bool = False
    system_prompt: str = ""
    tool_schemas: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    fixed: int = 0
    room: int = 0
    history_cap: int = 0
    summarize_history: bool = False
    history_count: int = 0
    attached: bool = False
    saver: Any = None
    thread: str | None = None
    approvals: Any = None
    resumed: bool = False
    recovered: bool = False
    tool_run: Any = None
    model: Any = None
    prefetched: bool = False            # ön aramayı ajan yaptı (adım modelin kendi aramasından ayırt edilmez)
    needs_documents: bool = True        # kaynak koruması uygulanır; yalnızca always ön kontrolü yanlışa çevirir (AKK)
    turn_tokens: int = 0                # ön aramalı turun boyu (soru + çağrı + sonuç): özetin kalan kısmı (KSD2 K1)
    started: float = field(default_factory=time.monotonic)   # koşunun başı (planın süresi oturum ömrüyle kırpılır)
    run_start: Callable[[], Awaitable[RunStart]] | None = None     # koşunun başı (özet konuşmayı sildiyse; GNS)
    plan_notice: str | None = None      # planın cevaba eklenen sabit notu (zorunlu adım, bütçe; PY)
    # Koşunun teslim edilen dosya sayacı (SM): kökte yeni, alt koşuda kökünkü (`SubRun.files`; `RunGraph` verir)
    files: FileQuota = field(default_factory=FileQuota)

    def measured(self, used: int) -> None:
        """Bağlam bütçesi (ADR-032): modele giden girdinin en büyüğü (konuşma + sabit kısım)."""
        self.result.context_tokens = max(self.result.context_tokens, used + self.fixed)

    def grounded(self) -> bool:
        """Akışın kaynak koruması, son cevapla aynı kural (`domain/grounding.py`)."""
        return not ungrounded(self.assistant, self.result.steps, self.toolbox.sources, attached=self.attached,
                              decided=self.result.decision is not None, needs_documents=self.needs_documents)

    def holds_text(self) -> bool:
        """Koruma henüz karar veremez (doküman okuma aracı var, arama koşmadı): ileti bitene kadar metin tutulur."""
        return undecided(self.assistant, self.result.steps, self.toolbox.sources, attached=self.attached,
                         decided=self.result.decision is not None)


def durable_writes(r: RunState) -> dict[str, Any]:
    """Arka plan koşusunda checkpoint sonraki adımdan önce yazılır (CY; LangGraph `durability`, varsayılanı beklemez):
    modelin turu kaydedilmeden araç başlamaz, kurtarmada çağrı kimliği aynı kalır. Alt grafikler kökten devralır."""
    return {"durability": "sync"} if r.ctx.durable and r.saver is not None else {}


async def stream_graph(r: RunState, agent: Any, graph_input: Any, config: dict[str, Any], sink: Sink) -> dict[str, Any]:
    """Akışlı koşu: değerler son durum, özel olaylar araç adımı, metin parçaları dayanak varsa (kaynak koruması).

    İlk araç turu bitene kadar metin tutulur (RM): arama henüz koşmadıysa iletinin metni ileti bitene kadar (çerçevenin
    `chunk_position="last"` parçası) bekler. İletinin herhangi bir parçasında araç çağrısı görüldüyse metin akmaz
    (cevap değil, araç öncesi söz; arama kaynaksız dönerse sabit cevap gelir); araçsız biten ileti tek parça akar.
    Tutma başlarken bir kez `general` bekleme olayı. Böylece akış ile son cevap (`finish_answer`) aynı kararı verir;
    kurtarılan koşu ve alt görev devamı da aynı kurala girer (koşunun kendi adımları, geri yüklenenler dahil)."""
    final: dict[str, Any] = {}
    held: dict[str, tuple[list[str], bool]] = {}     # ileti kimliği → (tutulan metin, araç çağrısı görüldü)
    announced = False
    async for mode, payload in agent.astream(graph_input, config=config, context=r.ctx,
                                             stream_mode=["messages", "values", "custom"], **durable_writes(r)):
        if mode == "values":
            final = payload
            continue
        if mode == "custom":                 # araç adımı (tool_middleware, get_stream_writer)
            await sink(payload)
            continue
        chunk, meta = payload
        info: dict[str, Any] = meta or {}
        # Özet çağrısı ve arama kipi ön kararı (alt asistanınki de) kullanıcıya akmaz. Mühürlü ajanda hiç akıtılmaz:
        # cevap kanarya denetiminden sonra tek parça gider (MP adım 5)
        if info.get("lc_source") in QUIET_SOURCES or not isinstance(chunk, AIMessageChunk) or r.assistant.canary:
            continue
        key, text = chunk.id or "", chunk.content if isinstance(chunk.content, str) else ""
        calls = bool(chunk.tool_call_chunks)
        if key in held or ((text or calls) and r.holds_text()):
            if text and not announced:
                announced = True
                if (event := r.tool_run.wait_event(GENERAL_WAIT)) is not None:
                    await sink(event)
            parts, tooled = held.get(key, ([], False))
            held[key] = ([*parts, text] if text else parts, tooled or calls)   # araç iletinin herhangi bir parçasında
            if chunk.chunk_position == "last":
                parts, tooled = held.pop(key)
                said = "".join(parts)
                if said and not tooled and r.grounded():
                    await sink({"type": "delta", "text": said})
            continue
        # Kaynak koruması devreye girecekse (arama koştu, dayanak yok) metin akıtılmaz: yerine sabit cevap gelir
        if text and r.grounded():
            await sink({"type": "delta", "text": text})
    return final


def execute_tool(toolbox: Toolbox, name: str, *, confirmed: bool = False) -> Callable[[dict[str, Any]], Awaitable[str]]:
    async def call(args: dict[str, Any]) -> str:
        return await toolbox.run(name, args, confirmed=confirmed)
    return call


def prompt_hints(r: RunState) -> tuple[str, ...]:
    """Ortam ipuçları: kuru çalıştırma, kod, tarayıcı (salt okunur), ses kanalı."""
    dry = r.write == "dry_run" and (any(b.write for b in r.mcp.values()) or r.web_write)
    return ((DRY_RUN_HINT,) if dry else ()) + ((CODE_ENVIRONMENT,) if r.code is not None else ()) + (
        (BROWSER_HINT,) if r.browser is not None else ()) + (
        (READ_ONLY_HINT,) if r.browser is not None and r.assistant.browser_read_only else ()) + (
        (VOICE_HINT,) if r.ctx.channel == "voice" else ())

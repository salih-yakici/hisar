"""Koşunun çerçeve ara katmanları (AM): plan aracı, koşu başına araç çağrısı ve tarayıcı adımı sınırı. Mekanizma
LangChain'in (ara katman kancaları, durum şeması)."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any, NotRequired

from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ClearToolUsesEdit,
    TodoListMiddleware,
    ToolCallLimitMiddleware,
)
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.runtime import Runtime

from hisar_core.limits import Limit
from modules.harness.domain.browser import PAGE_CLEARED, SCHEMAS
from modules.harness.domain.prompt import PLAN_PROMPT, PLAN_TOOL_DESCRIPTION
from modules.harness.services.tool_middleware import PLAN_TOOL


def plan_layer(enabled: bool) -> list[AgentMiddleware]:  # noqa: FBT001 DZ2 taban (ADR-094)
    """`write_todos`; çerçevenin varsayılan metni çağrı başına yaklaşık 2 bin jeton (ölçüm 2026-10-31)."""
    return [TodoListMiddleware(system_prompt=PLAN_PROMPT, tool_description=PLAN_TOOL_DESCRIPTION)] if enabled else []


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
                      browser: Any = None) -> list[AgentMiddleware]:
    """Tur sınırı aynı turdaki paralel çağrıları saymaz; koşu sınırını aşan çağrı reddedilir, model cevap verir.
    `shared`: alt görevse kökün oturumları; hakkı koşunun kalanıdır. Araç başına sınır aynı aracın döngüsünü tur
    sınırından önce keser; plan aracı sayılmaz (her adımda güncellenir). `browser`: bu çalıştırmanın tarayıcı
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
        used, blocked = state.get("hisar_browser_steps") or 0, []
        for call in calls:
            if used >= self._max:
                blocked.append(ToolMessage(
                    content=f"Araç başarısız: Bu koşuda tarayıcı adım sınırı doldu ({self._max}); bulduklarınla cevap "
                            "ver", tool_call_id=call["id"], name=call["name"], status="error"))
            else:
                used += 1
        return {"hisar_browser_steps": used, **({"messages": blocked} if blocked else {})}


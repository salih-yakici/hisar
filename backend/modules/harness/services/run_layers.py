"""Koşunun çerçeve ara katmanları (AM): plan aracı ve koşu başına araç çağrısı sınırı. Mekanizma LangChain'in."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from langchain.agents.middleware import (
    AgentMiddleware,
    ClearToolUsesEdit,
    TodoListMiddleware,
    ToolCallLimitMiddleware,
)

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


async def limit_layer(limits: Any, tenant: Any, shared: Any, tools: Sequence[str]) -> list[AgentMiddleware]:
    """Tur sınırı aynı turdaki paralel çağrıları saymaz; koşu sınırını aşan çağrı reddedilir, model cevap verir.
    `shared`: alt görevse kökün oturumları; hakkı koşunun kalanıdır. Araç başına sınır aynı aracın döngüsünü tur
    sınırından önce keser; plan aracı sayılmaz (her adımda güncellenir)."""
    left = shared.calls_left if shared is not None else None
    most = left if left is not None else await limits.get(tenant, Limit.AGENT_TOOL_CALLS_PER_RUN)
    each = await limits.get(tenant, Limit.AGENT_CALLS_PER_TOOL)
    return [*([ToolCallLimitMiddleware(run_limit=most)] if most else []),
            *([ToolCallLimitMiddleware(tool_name=name, run_limit=each) for name in tools if name != PLAN_TOOL]
              if each else [])]

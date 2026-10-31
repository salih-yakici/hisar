"""Koşunun çerçeve ara katmanları (AM): plan aracı ve koşu başına araç çağrısı sınırı. Mekanizma LangChain'in."""
from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware, TodoListMiddleware, ToolCallLimitMiddleware

from hisar_core.limits import Limit
from modules.harness.domain.prompt import PLAN_PROMPT, PLAN_TOOL_DESCRIPTION


def plan_layer(enabled: bool) -> list[AgentMiddleware]:
    """`write_todos`; çerçevenin varsayılan metni çağrı başına yaklaşık 2 bin jeton (ölçüm 2026-10-31)."""
    return [TodoListMiddleware(system_prompt=PLAN_PROMPT, tool_description=PLAN_TOOL_DESCRIPTION)] if enabled else []


async def call_limit_layer(limits: Any, tenant: Any, shared: Any = None) -> list[AgentMiddleware]:
    """Tur sınırı aynı turdaki paralel çağrıları saymaz; koşu sınırını aşan çağrı reddedilir, model cevap verir.
    `shared`: alt görevse kökün oturumları; hakkı koşunun kalanıdır."""
    left = shared.calls_left if shared is not None else None
    most = left if left is not None else await limits.get(tenant, Limit.AGENT_TOOL_CALLS_PER_RUN)
    return [ToolCallLimitMiddleware(run_limit=most)] if most else []

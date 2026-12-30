"""Araç katmanlarının sırası (H20 adım 2, ANAYASA §6.1 Ç1), dıştan içe: iz → kurum kuralı → yazma kipi → adım →
kayıtlı yanıt."""
from __future__ import annotations

from collections.abc import Callable

from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from modules.harness.services.tool_middleware import RecordedAnswers, ToolRules, ToolRun, ToolSteps
from modules.harness.services.tool_trace import ToolTrace
from modules.harness.services.write_gate import WriteGate


def tool_layers(run: ToolRun, confirmed: Callable[[str], BaseTool]) -> list[AgentMiddleware]:
    """Araç katmanları, dıştan içe."""
    rules = ToolRules(run)
    return [ToolTrace(run), rules, WriteGate(run, rules, confirmed), ToolSteps(run), RecordedAnswers(run)]

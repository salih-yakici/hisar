"""Koşu izinin araç katmanı (ADR-050; H20 adım 7b): her araç çağrısının süresi ve sonucu ize, birikimleri araç
iletisinin `artifact`'ına; kurtarılan koşuda oradan geri."""
from __future__ import annotations

import time
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from hisar_core.json_values import as_array, is_object
from modules.harness.domain import run_trail
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.services.tool_middleware import Handler, ToolRun, call_context
from modules.harness.services.toolbox import Toolbox


class ToolTrace(AgentMiddleware):
    """Koşu izi (ADR-050): en dıştaki katman; adımlar içeride yazılır, burada süre ve özet eklenir."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        result, toolbox = self._run.result, self._run.toolbox
        before, cited, traced = len(result.steps), len(toolbox.sources), len(result.trace)
        started_at = time.monotonic()
        try:
            out = await handler(request)
        finally:
            ms = int((time.monotonic() - started_at) * 1000)
            for s in result.steps[before:] or [Step(request.tool_call["name"], {}, False, "failed")]:
                result.trace.append({"k": "tool", "tool": s.tool[:120], "ok": s.ok, "ms": ms,
                                     **({"error": s.error} if s.error else {}),
                                     **({"count": s.count} if s.count is not None else {}),
                                     **({"pending": True} if s.pending else {})})
        message = _tool_message(out)
        if message is not None and message.artifact is None:
            run_id = call_context(request).run_id
            message.artifact = run_trail.pack(result.steps[before:], toolbox.sources[cited:], result.trace[traced:],
                                              str(run_id) if run_id else None)
        return out


def _tool_message(out: Any) -> ToolMessage | None:
    """Aracın iletisi: doğrudan ya da durumu da güncelleyen `Command`'ın içinde (`search_tools`)."""
    if isinstance(out, ToolMessage):
        return out
    if isinstance(out, Command) and is_object(out.update):
        return next((m for m in as_array(out.update.get("messages")) if isinstance(m, ToolMessage)), None)
    return None


def restore_trail(messages: list[Any], result: AgentResult, toolbox: Toolbox, run: str) -> None:
    """Kurtarılan koşu (H20 adım 7b): checkpoint'teki bu koşunun araç iletilerinin `artifact`'ından adımlar,
    kaynaklar ve iz (thread'de önceki koşularınki alınmaz)."""
    for message in messages:
        if isinstance(message, ToolMessage):
            steps, sources, trace = run_trail.unpack(message.artifact, run)
            result.steps.extend(steps)
            toolbox.restore_sources(sources)
            result.trace.extend(trace)

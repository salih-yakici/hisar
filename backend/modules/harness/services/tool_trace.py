"""Koşu izinin araç katmanı (ADR-050; H20 adım 7b, KAY): her araç çağrısının süresi ve sonucu ize, birikimleri araç
iletisinin `artifact`'ına; kurtarılan koşuda oradan geri. Sınıra takılan çağrı ayrı kancada (`RefusedCalls`)."""
from __future__ import annotations

import asyncio
import time
from collections import Counter
from collections.abc import Collection
from dataclasses import replace
from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState, ToolCallRequest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.runtime import Runtime
from langgraph.types import Command

from hisar_core.json_values import as_array, is_object
from modules.harness.domain import run_trail
from modules.harness.domain.agent import UNDEFINED_TOOL, AgentResult, Step
from modules.harness.domain.run_timeline import add_files, tool_event
from modules.harness.services.call_trail import RunTrail, inside, open_call, with_cut
from modules.harness.services.detail_capture import capture_inputs, detail_share, restore_details
from modules.harness.services.tool_middleware import Handler, ToolRun, call_args, call_context
from modules.harness.services.toolbox import Toolbox


class ToolTrace(AgentMiddleware):
    """Koşu izi (ADR-050): en dıştaki katman; adımlar içeride yazılır, burada süre ve özet eklenir."""

    def __init__(self, run: ToolRun) -> None:
        super().__init__()
        self._run = run

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, steps = self._run, self._run.result.steps
        before, cited, pages = len(steps), len(run.toolbox.sources), set(run.trail.pages)
        own, events = list[Step](), list[dict[str, Any]]()
        started_at, cut = time.monotonic(), False
        with open_call(run.trail, str(request.tool_call.get("id") or "")) as call:
            name, args = request.tool_call["name"], call_args(request)
            if request.tool is not None or run.binding(request) is not None:
                capture_inputs(run.toolbox.step_name(name, args), args)
            try:
                out = await handler(request)
            except asyncio.CancelledError:
                cut = True
                raise
            finally:
                ms = int((time.monotonic() - started_at) * 1000)
                for i in range(before, len(steps)):
                    if call.owns(steps[i]):         # paralel çağrının adımı araya girmiş olabilir
                        steps[i] = replace(steps[i], ms=ms) if steps[i].ms is None else steps[i]
                        own.append(steps[i])
                # Yazılmış adımın içinde kesilen çağrı (süresi dolan alt koşu) yalnız izde, o adımın altında
                late = [s for s in call.inner if not any(s is c for o in own for c in o.children)]
                placed = [s for s in late if inside(s, own)]
                run.result.unfinished += placed
                events += [tool_event(with_cut(s, placed)) for s in own]
                # Adımını yazamadan biten çağrı (durdurulan koşu, beklenmeyen hata) da alt adımlarıyla izde kalır
                lost = [s for s in late if not inside(s, own)]
                if not own or (cut and lost):
                    name, own_id = call.running or (run.toolbox.step_name(name, args), call.id)
                    run.result.unfinished.append(run.sealed(with_cut(
                        Step(name, {}, False, "failed", call_id=own_id, ms=ms,
                             undefined=request.tool is None and run.binding(request) is None), lost)))
                    events.append(tool_event(run.result.unfinished[-1]))
                if call.files:
                    add_files(events[-1], call.files)
                run.result.trace.extend(events)
        message = _tool_message(out)
        if message is not None and message.artifact is None:
            run_id = call_context(request).run_id
            own_run = str(run_id) if run_id else None
            message.artifact = {
                **run_trail.pack(own, run.toolbox.sources[cited:], [*call.events, *events], own_run),
                **detail_share(run.trail, call.id, run.trail.pages - pages, own_run)}
        return out


def _tool_message(out: Any) -> ToolMessage | None:
    """Aracın iletisi: doğrudan ya da durumu da güncelleyen `Command`'ın içinde (`search_tools`)."""
    if isinstance(out, ToolMessage):
        return out
    if isinstance(out, Command) and is_object(out.update):
        return next((m for m in as_array(out.update.get("messages")) if isinstance(m, ToolMessage)), None)
    return None


def restore_trail(messages: list[Any], result: AgentResult, toolbox: Toolbox, trail: RunTrail, run: str) -> None:
    """Kurtarılan koşu (H20 adım 7b): checkpoint'teki bu koşunun araç iletilerinin `artifact`'ından adımlar,
    kaynaklar, iz ve koşu ayrıntısı (thread'de önceki koşularınki alınmaz)."""
    for message in messages:
        if isinstance(message, ToolMessage):
            steps, sources, trace = run_trail.unpack(message.artifact, run)
            result.steps.extend(steps)
            toolbox.restore_sources(sources)
            result.trace.extend(trace)
            restore_details(message.artifact, trail, run)


class RefusedCalls(AgentMiddleware):
    """Araç ya da tarayıcı sınırına takılan çağrılar ize (KAY): model turunun iletisindeki bir çağrının hata iletisi
    araçlar koşmadan yazılmışsa sınır katmanı reddetmiştir. Listede sınır katmanlarından önce durur: çerçeve
    `after_model`'i sondan başa çalıştırır. İki katman aynı çağrıyı reddedebilir, çağrı bir kez sayılır. Tipli çıktının
    iletisi hata durumunda değildir, sayılmaz."""

    def __init__(self, run: ToolRun, known: Collection[str]) -> None:
        """`known`: koşunun tanıdığı araç adları; modelin uydurduğu ad kayda aynen girmez."""
        super().__init__()
        self._run, self._known = run, known

    async def aafter_model(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        messages = state["messages"]
        at = next((i for i in range(len(messages) - 1, -1, -1) if isinstance(messages[i], AIMessage)), len(messages))
        refused = {m.tool_call_id for m in messages[at:] if isinstance(m, ToolMessage) and m.status == "error"}
        calls = [c for m in messages[at:at + 1] if isinstance(m, AIMessage) for c in m.tool_calls if c["id"] in refused]
        names = (self._run.shown_name(c["name"], c["args"]) if c["name"] in self._known else UNDEFINED_TOOL
                 for c in calls)
        for tool, count in Counter(names).items():
            self._run.result.trace.append({"k": "limit", "tool": tool[:120], "count": count})
        return None

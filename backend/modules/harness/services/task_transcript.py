"""Görev koşusunun canlı adımları (GK): koşu sürerken adımlar checkpoint'te, araç iletilerinin `artifact`'ında
(`run_trail`). Biten alt görevinkiler kökte; süren alt görevinkiler iç içe grafiğin ad alanında. İçerik loglanmaz;
yalnızca görevin sahibine döner (`TaskService.transcript`). Mühürlü ajanın adımları zaten ayıklanmış saklanır.
"""
from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage, ToolCall, ToolMessage

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.domain.subtask import SUB_TASK_STEP, SUB_TASK_TOOL
from modules.harness.services.run_result import step_out

_CHECKPOINTS_MAX = 300


def _messages(checkpoint: Any) -> list[Any]:
    return checkpoint.checkpoint["channel_values"].get("messages") or []


def _steps(messages: list[Any]) -> list[Step]:
    out: list[Step] = []
    for m in messages:
        if isinstance(m, ToolMessage):
            out.extend(run_trail.unpack(m.artifact)[0])
    return out


def _in_flight(messages: list[Any]) -> list[ToolCall]:
    """Sonucu henüz gelmemiş `sub_task` çağrıları."""
    done = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    return [c for m in messages if isinstance(m, AIMessage) for c in m.tool_calls
            if c["name"] == SUB_TASK_TOOL and c.get("id") not in done]


async def live_steps(saver: Any, thread: str) -> list[dict[str, Any]]:
    """Thread'in son durumundan adımlar; süren alt görev `running: true`, tekse iç adımlarıyla."""
    latest: dict[str, Any] = {}
    async for item in saver.alist({"configurable": {"thread_id": thread}}, limit=_CHECKPOINTS_MAX):
        latest.setdefault(item.config["configurable"].get("checkpoint_ns") or "", item)
    root = latest.get("")
    if root is None:
        return []
    messages = _messages(root)
    out = [step_out(s) for s in _steps(messages)]
    running = _in_flight(messages)
    nested = [step_out(s) for ns, item in latest.items() if ns for s in _steps(_messages(item))]
    for call in running:
        args = call.get("args") or {}
        out.append({"tool": f"{SUB_TASK_STEP}{args.get('skill') or 'general'}", "ok": True, "running": True,
                    "arguments": {"task": str(args.get("task") or "")[:200]},
                    **({"steps": nested} if len(running) == 1 and nested else {})})
    return out

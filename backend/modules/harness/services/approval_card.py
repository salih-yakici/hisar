"""Onay kartı (ADR-040, ADR-044): koşunun sonucuna yazılan bekleyen işlem ve adımı; kurtarılan koşuda aynı kartın
kayıttan yeniden gösterilmesi (CY). Kararın uygulanması `write_gate.py::await_card`'da."""
from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from hisar_core.limits import Limit
from modules.harness.domain.agent import ProposedAction, Step
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.tasks import write_digest
from modules.harness.ports import PendingAction
from modules.harness.services.tool_middleware import ToolRun, step_args
from modules.harness.services.toolbox import McpBinding

log = logging.getLogger("hisar.agent")


async def task_unknown(run: ToolRun, connection: str, tool: str, args: dict[str, Any], ctx: RunContext) -> bool:
    """Görevde bu işleme ya da koşuda bu araca cevap gelmemiş mi (CY2 Y3, G3); sürmekte olan yazma sayılmaz."""
    caller = ctx.caller
    if run.autonomy is None or caller.task_id is None or ctx.run_id is None:
        return False
    return (connection, tool) in run.approvals.unanswered or await run.autonomy.unknown(
        caller.tenant_id, UUID(caller.task_id), ctx.run_id, connection, tool, write_digest(connection, tool, args),
        await run.limits.get(caller.tenant_id, Limit.TASK_AUTO_DEDUPE_H), run.approvals.since)


async def _unknown_before(run: ToolRun, saved: PendingAction, ctx: RunContext) -> bool:
    return (run.pending is not None and await run.pending.unknown_before(
        ctx.caller.tenant_id, run.approvals.thread, saved.connection_slug, saved.tool)
    ) or await task_unknown(run, saved.connection_slug, saved.tool, saved.arguments, ctx)


async def show_card(run: ToolRun, binding: McpBinding, saved: PendingAction, ctx: RunContext) -> None:
    """Kart ve bekleyen adım, kayıttaki argüman ve süreyle."""
    portal = ctx.caller.is_portal_chat
    run.result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, saved.arguments,
                                               saved.expires_at.isoformat(),
                                               catalog=binding.catalog_slug if portal else None,
                                               title=binding.title if portal else None,
                                               four_eyes=saved.four_eyes,
                                               outcome_unknown_before=await _unknown_before(run, saved, ctx))
    shown = step_args(binding.step, saved.arguments, ctx.caller)
    await run.add_step(Step(binding.step, shown, True, None, pending=True))
    log.info("agent.tool", extra={"tool": "mcp", "ok": True, "pending": True})


async def show_again(run: ToolRun, binding: McpBinding, saved: PendingAction, call_id: str, ctx: RunContext) -> None:
    """Koşu var olan kartta yeniden durdu: karar başka işlemindi ya da karar gelmeden düşüldü. Aynı kart (kimlik,
    argüman, süre) döner; yeni öneri yazılmaz, süre uzamaz. Koşuda tek kart gösterilir. Yalnız bekleyen işlem, yalnız
    sahibine ve kök asistanında gösterilir; gösterilemeyen kartta koşu `finish`'te kapanır."""
    claimed = run.approvals.claimed
    if claimed and claimed[0] not in (call_id, str(saved.id)):
        return
    if saved.status != ActionStatus.PENDING or (saved.user, saved.assistant_slug) != (
            ctx.caller.user, run.approvals.slug):
        log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "card_closed"})
        return
    claimed.append(call_id)
    await show_card(run, binding, saved, ctx)

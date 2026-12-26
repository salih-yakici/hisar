"""Onay kartı (ADR-040, ADR-044): koşunun sonucuna yazılan bekleyen işlem ve adımı; kurtarılan koşuda aynı kartın
kayıttan yeniden gösterilmesi (CY). Kararın uygulanması `write_gate.py::await_card`'da."""
from __future__ import annotations

import logging

from modules.harness.domain.agent import ProposedAction, Step
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.domain.run_context import RunContext
from modules.harness.ports import PendingAction
from modules.harness.services.tool_middleware import ToolRun, step_args
from modules.harness.services.toolbox import McpBinding

log = logging.getLogger("hisar.agent")


async def show_card(run: ToolRun, binding: McpBinding, saved: PendingAction, ctx: RunContext) -> None:
    """Kart ve bekleyen adım, kayıttaki argüman ve süreyle."""
    portal = ctx.caller.is_portal_chat
    run.result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, saved.arguments,
                                               saved.expires_at.isoformat(),
                                               catalog=binding.catalog_slug if portal else None,
                                               title=binding.title if portal else None,
                                               four_eyes=saved.four_eyes)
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

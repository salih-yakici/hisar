"""Dış yazmanın sonucu (CY, CY2; ADR-046 eki): başladı → yapıldı / hata / cevap gelmedi. Cevap gelmediyse ya da süreç
sonucu kaydetmeden düştüyse çağrı yinelenmez; yapıldı da yapılmadı da denmez, kullanıcı hedef sistemden kontrol eder."""
from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from langchain.agents.middleware import ToolCallRequest
from langchain_core.messages import ToolMessage

from hisar_core import metrics
from hisar_core.limits import Limit
from modules.harness.domain.agent import ActionDecision, Step
from modules.harness.domain.four_eyes import NETWORK_CODE, ActionStatus, WriteOutcome
from modules.harness.domain.run_context import RunContext
from modules.harness.ports import CallStart, PendingAction
from modules.harness.services.answer_checks import EXECUTED_WRITE, UNKNOWN_WRITE
from modules.harness.services.approval_check import (
    CODE_INTERRUPTED,
    WRITE_DONE,
    WRITE_FAILED,
    WRITE_INTERRUPTED,
    WRITE_TIMED_OUT,
)
from modules.harness.services.tool_middleware import Handler, ToolRun, call_args, step_args, tool_message
from modules.harness.services.toolbox import McpBinding

log = logging.getLogger("hisar.agent")


async def saved_call(run: ToolRun, call_id: str, ctx: RunContext) -> PendingAction | None:
    """Çağrının kaydı: kart ya da onaysız yazma (kökün thread'i, zincirle önekli çağrı kimliği)."""
    if not call_id or run.pending is None or run.thread is None:
        return None
    return await run.pending.find(ctx.caller.tenant_id, run.approvals.thread, f"{run.approvals.prefix}{call_id}")


async def settle(run: ToolRun, ctx: RunContext, outcome: WriteOutcome, call_id: str,
                 auto_write: uuid.UUID | None = None, action_id: uuid.UUID | None = None) -> None:
    """Yürütülen yazmanın sonucu: onaylı işlemin kararı, işlemin ya da görevin (`auto_write`) satırı. Dış çağrı artık
    yapıldı: satır yazılamazsa cevap değişmez, satır sonuçsuz kalır; koşu bu sırada iptal edilse de yazım biter."""
    if action_id is not None:
        run.result.decision = ActionDecision(
            action_id, ActionStatus.APPROVED if outcome == WriteOutcome.DONE else ActionStatus.FAILED)
    saving = asyncio.ensure_future(_save(run, ctx, outcome, call_id, auto_write, action_id))
    try:
        await asyncio.shield(saving)
    except Exception:
        log.warning("agent.write_outcome_not_saved", exc_info=True)


async def _save(run: ToolRun, ctx: RunContext, outcome: WriteOutcome, call_id: str, auto_write: uuid.UUID | None,
                action_id: uuid.UUID | None) -> None:
    tenant = ctx.caller.tenant_id
    if auto_write is not None and run.autonomy is not None:
        metrics.observe_task_auto_write("ok" if outcome == WriteOutcome.DONE else "failed", ctx.caller.task_level)
        await run.autonomy.finish(tenant, uuid.UUID(ctx.caller.task_id), auto_write,
                                  ok=None if outcome == WriteOutcome.NO_REPLY else outcome == WriteOutcome.DONE,
                                  failures_to_lower=await run.limits.get(tenant, Limit.TASK_AUTO_FAILURES_TO_LOWER),
                                  answer_s=run.timeout_s)
        return
    if action_id is None:                         # API'nin onaysız yazması: satırı çağrı kimliğiyle
        saved = await saved_call(run, call_id, ctx)
        action_id = saved.id if saved is not None and saved.automatic else None
    if action_id is not None and run.pending is not None:
        await run.pending.finish(tenant, action_id, outcome)


async def unanswered(run: ToolRun, request: ToolCallRequest, binding: McpBinding, args: dict[str, Any],
                     ctx: RunContext, *, error: str, reason: str) -> ToolMessage:
    """Sonucu bilinmeyen yazmanın adımı ve modele giden iletisi; koşuda aynı araç bundan sonra onaya düşer (G3)."""
    run.approvals.unanswered.add((binding.connection_slug, binding.tool))
    run.result.unknown_write = True
    await run.add_step(Step(binding.step, step_args(binding.step, args, ctx.caller), False, error,
                            message=None if ctx.caller.is_embed else reason,
                            auto=str(request.tool_call.get("id") or "") in run.auto_calls))
    log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "outcome_unknown", "error": error})
    return _unknown_message(request, reason)


def _unknown_message(request: ToolCallRequest, reason: str) -> ToolMessage:
    message = tool_message(request, f"Araç sonucu alınamadı: {reason}. İşlem yapılmış da olabilir: yapıldı "
                                    "ya da yapılmadı deme, kullanıcı istemeden bu aracı yeniden çağırma. Bunu "
                                    "kullanıcıya kısaca söyle.")
    return message.model_copy(update={"additional_kwargs": {UNKNOWN_WRITE: True}})


async def timed_out(run: ToolRun, request: ToolCallRequest, binding: McpBinding, args: dict[str, Any],
                    ctx: RunContext) -> ToolMessage:
    return await unanswered(run, request, binding, args, ctx, error="timeout", reason=WRITE_TIMED_OUT)


async def already_started(run: ToolRun, request: ToolCallRequest, binding: McpBinding, saved: PendingAction | None,
                          args: dict[str, Any], ctx: RunContext, outcome: WriteOutcome | None = None) -> ToolMessage:
    """Dış çağrı daha önce başlamış: hiçbir yoldan yinelenmez. `saved`: çağrının kaydı, `outcome`: görevin satırından
    okunan sonuç. Bilinen sonuç olduğu gibi söylenir (CY2 D3); bilinmiyorsa kayıt "cevap gelmedi" olur."""
    outcome = saved.outcome if saved is not None else outcome
    action_id = saved.id if saved is not None and not saved.automatic else None
    if outcome in (None, WriteOutcome.NO_REPLY):
        if saved is not None:
            await settle(run, ctx, WriteOutcome.NO_REPLY, str(request.tool_call.get("id") or ""), action_id=action_id)
        return await unanswered(run, request, binding, args, ctx, error="failed", reason=WRITE_INTERRUPTED)
    done = outcome == WriteOutcome.DONE
    if action_id is not None:
        run.result.decision = ActionDecision(action_id, ActionStatus.APPROVED if done else ActionStatus.FAILED)
    reason = WRITE_DONE if done else WRITE_FAILED
    run.result.executed_write |= done
    await run.add_step(Step(binding.step, step_args(binding.step, args, ctx.caller), done,
                            None if done else "tool_error", message=None if ctx.caller.is_embed else reason))
    log.info("agent.tool", extra={"tool": "mcp", "ok": done, "decision": "outcome_known"})
    message = tool_message(request, f"{reason}. Aracı yeniden çağırma, bunu kullanıcıya kısaca söyle.")
    return message.model_copy(update={"additional_kwargs": {EXECUTED_WRITE: True} if done else {},
                                      "status": "success" if done else "error"})


async def network_code(run: ToolRun, request: ToolCallRequest, handler: Handler, ctx: RunContext) -> Any:
    """Arka plan koşusunda ağa çıkan kod (CY2 Y6): çağrıdan önce işaretlenir; kurtarmada işaret varsa yeniden koşmaz.
    Onay kapısı değildir. Satırda kod metni yoktur."""
    scope, call_id = run.approvals, str(request.tool_call.get("id") or "")
    if run.pending is None or not call_id or await run.pending.record_auto(
            ctx.caller.tenant_id, ctx.caller.user or "api", run.assistant.slug, *NETWORK_CODE, thread_id=scope.thread,
            tool_call_id=f"{scope.prefix}{call_id}") == CallStart.GRANTED:
        response = await handler(request)
        failed = isinstance(response, ToolMessage) and response.status == "error"
        await settle(run, ctx, WriteOutcome.ERROR if failed else WriteOutcome.DONE, call_id)
        return response
    _, step = NETWORK_CODE
    run.result.unknown_write = True
    await run.add_step(Step(step, step_args(step, call_args(request), ctx.caller), False, "failed",
                            message=None if ctx.caller.is_embed else CODE_INTERRUPTED))
    log.info("agent.tool", extra={"tool": step, "ok": False, "decision": "outcome_unknown", "error": "failed"})
    return _unknown_message(request, CODE_INTERRUPTED)

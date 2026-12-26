"""Sonucu bilinmeyen yazma (CY, ADR-046 eki): dış çağrı başladı, sonucu kaydedilmeden süreç düştü. Çağrı yinelenmez;
yapıldı da yapılmadı da denmez, kullanıcı hedef sistemden kontrol eder."""
from __future__ import annotations

import logging
from typing import Any

from langchain.agents.middleware import ToolCallRequest
from langchain_core.messages import ToolMessage

from modules.harness.domain.agent import ActionDecision, Step
from modules.harness.domain.four_eyes import ActionStatus
from modules.harness.domain.run_context import RunContext
from modules.harness.ports import PendingAction
from modules.harness.services.answer_checks import UNKNOWN_WRITE
from modules.harness.services.approval_check import WRITE_INTERRUPTED
from modules.harness.services.tool_middleware import ToolRun, step_args, tool_message
from modules.harness.services.toolbox import McpBinding

log = logging.getLogger("hisar.agent")


async def outcome_unknown(run: ToolRun, request: ToolCallRequest, binding: McpBinding, saved: PendingAction | None,
                          args: dict[str, Any], ctx: RunContext) -> ToolMessage:
    """`saved`: çağrının kaydı (`failed` olur); onaylı kartsa kararı da `failed`, onaysız yazmada karar yoktur."""
    if saved is not None and run.pending is not None:
        await run.pending.failed(ctx.caller.tenant_id, saved.id)
        if not saved.automatic:
            run.result.decision = ActionDecision(saved.id, ActionStatus.FAILED)
    await run.add_step(Step(binding.step, step_args(binding.step, args, ctx.caller), False, "failed",
                            message=None if ctx.caller.is_embed else WRITE_INTERRUPTED))
    log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "outcome_unknown"})
    run.result.unknown_write = True
    message = tool_message(request, f"Araç sonucu alınamadı: {WRITE_INTERRUPTED}. İşlem yapılmış da olabilir: yapıldı "
                                    "ya da yapılmadı deme, kullanıcı istemeden bu aracı yeniden çağırma. Bunu "
                                    "kullanıcıya kısaca söyle.")
    return message.model_copy(update={"additional_kwargs": {UNKNOWN_WRITE: True}})

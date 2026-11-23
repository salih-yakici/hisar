"""Thread'de süren koşu: onay kararıyla devam (ADR-044) ve mühürlü thread işareti (MP D3)."""
from __future__ import annotations

from typing import Any

from hisar_core.errors import AppError
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.decision import Decision as ApprovalDecision
from modules.harness.domain.decision import DecisionKind
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_trail import SEALED_KEY
from modules.harness.ports import PendingActions


async def resume_thread(pending_actions: PendingActions | None, ctx: RunContext, assistant: AssistantDefinition,
                        action: ApprovalDecision, saver: Any) -> str:
    """Kullanıcının kararı (ADR-044): işlem kilitlenip karar yazılır; aynı çalıştırmanın thread'i döner.
    Durum yoksa (süre doldu, süpürüldü, eski kayıt) işlem başarısız sayılır ve süresi doldu denir."""
    caller = ctx.caller
    assert pending_actions is not None and caller.user is not None
    pending = await pending_actions.decide(caller.tenant_id, action.id, caller.user, assistant.slug,
                                           approve=action.approved,
                                           again=ctx.recovering, edited=action.kind == DecisionKind.EDIT)
    state = await saver.aget_tuple({"configurable": {"thread_id": pending.thread_id}}) \
        if saver is not None and pending.thread_id else None
    if state is None:
        await pending_actions.failed(caller.tenant_id, action.id)
        raise AppError("mcp_action_expired", 410, "İşlemin onay süresi doldu; asistandan yeniden iste")
    return str(pending.thread_id)


async def sealed_thread(saver: Any, thread: str | None) -> bool:
    if thread is None:
        return False
    last = await saver.aget_tuple({"configurable": {"thread_id": thread}})
    meta: dict[str, Any] = (last.metadata or {}) if last is not None else {}
    return bool(meta.get(SEALED_KEY))

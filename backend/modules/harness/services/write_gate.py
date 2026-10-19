"""Yazma araçlarının kaderi (ADR-040, ADR-044, ADR-046, ADR-075): kuru çalıştırma, API'de otomatik onay, görevde
kurala uyan onaysız yazma (kademe 3), onay için durma (`interrupt`). Araç katmanlarının biri (`tool_middleware`).
Yazma aracı ToolNode'a yalnızca onaydan sonra, onaylanmış araç nesnesiyle gider (`request.override(tool=…)`).
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import interrupt

from hisar_core import metrics
from hisar_core.limits import Limit
from modules.harness.domain.agent import ActionDecision, ProposedAction, Step
from modules.harness.domain.policy import auto_approved, task_auto
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.tasks import write_digest
from modules.harness.services.tool_middleware import (
    Handler,
    ToolRules,
    ToolRun,
    _args,
    _ctx,
    _message,
    step_args,
)
from modules.harness.services.toolbox import McpBinding

log = logging.getLogger("hisar.agent")


class WriteGate(AgentMiddleware):
    """Yazma araçlarının bu kanaldaki kaderi (ADR-040/044/046): kuru, otomatik ya da onay için durma."""

    def __init__(self, run: ToolRun, rules: ToolRules, confirmed: Callable[[str], BaseTool]) -> None:
        """`confirmed`: araç adı → onaylanmış yürütmeyle aynı araç (ToolNode yalnızca onu çalıştırır)."""
        super().__init__()
        self._run, self._rules, self._confirmed = run, rules, confirmed

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Handler) -> Any:
        run, binding = self._run, self._run.binding(request)
        if binding is None or not binding.write:
            return await handler(request)
        args, call_id, ctx = _args(request), str(request.tool_call.get("id") or ""), _ctx(request)
        if run.write == "dry_run":
            return await self._dry_run(request, binding, args, ctx)
        forced = call_id in self._rules.forced
        action_id: uuid.UUID | None = None
        auto_write = None if forced else await self._task_auto(binding, args, call_id, ctx)
        if auto_write is not None:
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "decision": "task_auto"})
        elif not forced and auto_approved(ctx.channel, run.assistant.api_write, run.assistant.api_auto_tools,
                                          binding.tool):
            # API'de yöneticinin seçtiği araç: onaysız çalışır, denetime yazılır (ADR-046)
            if run.pending is not None:
                await run.pending.record_auto(ctx.caller.tenant_id, ctx.caller.user or "api", run.assistant.slug,
                                              binding.connection_slug, binding.tool)
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "decision": "auto"})
        else:
            approval = await self._await_approval(binding, args, call_id, ctx)
            if isinstance(approval, str):
                return _message(request, approval)
            action_id = approval
        response = await handler(request.override(tool=self._confirmed(request.tool_call["name"])))
        if auto_write is not None and run.autonomy is not None:
            ok = not (isinstance(response, ToolMessage) and response.status == "error")
            limit = await run.limits.get(ctx.caller.tenant_id, Limit.TASK_AUTO_FAILURES_TO_LOWER)
            await run.autonomy.finish(ctx.caller.tenant_id, uuid.UUID(ctx.caller.task_id), auto_write, ok, limit)
        if action_id is not None:
            ok = not (isinstance(response, ToolMessage) and response.status == "error")
            run.result.decision = ActionDecision(action_id, "approved" if ok else "failed")
            if not ok and run.pending is not None:
                await run.pending.failed(ctx.caller.tenant_id, action_id)
        return response

    async def _task_auto(self, binding: McpBinding, args: dict, call_id: str, ctx: RunContext) -> uuid.UUID | None:
        """Kademe 3 görevde kurala uyan yazma (ADR-075): kullanıcı kimlikli bağlantı, bütçe ve tekrar koruması
        tutarsa onaysız çalışır ve kaydedilir (kayıt kimliği döner); tutmazsa None — yazma onaya düşer."""
        run, caller = self._run, ctx.caller
        if run.autonomy is None or caller.task_id is None or ctx.run_id is None or not task_auto(
                ctx.channel, caller.task_level, call_id in self._rules.auto, binding.per_user):
            return None
        tenant, task = caller.tenant_id, uuid.UUID(caller.task_id)
        digest = write_digest(binding.connection_slug, binding.tool, args)
        blocked = await run.autonomy.blocked(
            tenant, task, ctx.run_id, digest, await run.limits.get(tenant, Limit.TASK_AUTO_WRITES_PER_RUN),
            await run.limits.get(tenant, Limit.TASK_AUTO_WRITES_PER_DAY),
            await run.limits.get(tenant, Limit.TASK_AUTO_DEDUPE_H))
        if blocked is not None:
            metrics.observe_task_auto_write(blocked)
            log.info("agent.tool", extra={"tool": "mcp", "decision": "task_auto_blocked", "reason_code": blocked})
            return None
        run.auto_calls.add(call_id)
        return await run.autonomy.record(tenant, task, ctx.run_id, binding.connection_slug, binding.tool, digest,
                                         caller.user or "", run.assistant.slug)

    async def _dry_run(self, request: ToolCallRequest, binding: McpBinding, args: dict,
                       ctx: RunContext) -> ToolMessage:
        """Kuru çalıştırma (önizleme, değerlendirme): dış sisteme gitmez; açıkça işaretli."""
        run = self._run
        shown = step_args(binding.step, args, ctx.caller)
        await run.add_step(Step(binding.step, shown, True, None, dry_run=True))
        log.info("agent.tool", extra={"tool": "mcp", "ok": True, "dry_run": True})
        return _message(request, "[kuru çalıştırma]\nİşlem yapılmadı (kuru çalıştırma). Gerçek kanalda kullanıcı "
                                 f"onayıyla şu çağrı yapılırdı: {binding.tool}("
                                 f"{json.dumps(args, ensure_ascii=False)[:500]}). Değişikliğin yapıldığını söyleme.")

    async def _await_approval(self, binding: McpBinding, args: dict, call_id: str,
                              ctx: RunContext) -> uuid.UUID | str:
        """Onay için dur (ADR-044): işlem yazılır, çalıştırma `interrupt` ile durur; karar gelince aynı
        çalıştırma buradan sürer. Devamda düğüm baştan çalışır — öneri (thread, çağrı) ile tekildir."""
        run = self._run
        assert run.pending is not None and ctx.caller.user is not None and run.thread is not None
        approvals, tenant = run.approvals, ctx.caller.tenant_id
        call_id = f"{approvals.prefix}{call_id}" if call_id else call_id     # alt asistanda zincirle önekli
        existing = await run.pending.find(tenant, approvals.thread, call_id) if call_id else None
        if existing is None:
            claimed = approvals.claimed
            if claimed and claimed[0] != call_id:          # await'ten önce: paralel çağrıda yarış yok
                return ("Bu cevapta zaten onay bekleyen bir işlem var. Başka yazma işlemi önerme; kullanıcı önce onu "
                        "onaylasın ya da vazgeçsin.")
            claimed.append(call_id)
            ttl = await run.limits.get(tenant, Limit.TASK_APPROVAL_TTL_S if ctx.channel == "task"
                                       else Limit.MCP_ACTION_TTL_S)      # görevde sahibi sonra bakar (OT O2)
            # Kayıt kökün thread'i ve asistanıyla (ADR-054): karar kökte verilir, zincir oradan sürer
            saved = await run.pending.propose(tenant, ctx.caller.user, approvals.slug, binding.connection_slug,
                                              binding.tool, args, ttl, thread_id=approvals.thread,
                                              tool_call_id=call_id)
            run.result.pending_action = ProposedAction(saved.id, binding.connection, binding.tool, args,
                                                       saved.expires_at.isoformat())
            shown = step_args(binding.step, args, ctx.caller)
            await run.add_step(Step(binding.step, shown, True, None, pending=True))
            log.info("agent.tool", extra={"tool": "mcp", "ok": True, "pending": True})
            action_id = saved.id
        else:
            action_id = existing.id
        decision = interrupt({"action_id": str(action_id)})      # ilk geçişte burada durur
        if decision == "approve":
            return action_id
        run.result.decision = ActionDecision(action_id, "rejected")
        await run.add_step(Step(binding.step, {}, False, "rejected"))
        log.info("agent.tool", extra={"tool": "mcp", "ok": False, "decision": "rejected"})
        return "Kullanıcı bu işlemi onaylamadı; işlem YAPILMADI. Bunu kısaca belirt."

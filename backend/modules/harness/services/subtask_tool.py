"""`sub_task` aracı (AM3, ADR-083): işin bir parçasını temiz bağlamlı, skill kapsamlı alt ajana yaptırma.

`DelegateTool` deseni: alt koşu aracın içinde iç içe grafik; yazma önerisi kökün onay kartı, karar tek
`Command(resume)` ile sürer (ADR-054). Fark: ayrı yayınlanmış asistan değil asistanın daraltılmış kopyası, ortak
çalışma alanı ve tipli sonuç.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any, Literal

from langchain_core.messages import ToolMessage
from langgraph.errors import GraphInterrupt
from pydantic import BaseModel, Field

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain import tool_result
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.subtask import (
    GENERAL,
    SUB_TASK_STEP,
    SUB_TASK_TOOL,
    SharedSessions,
    browser_write_scope,
    narrowed,
)
from modules.harness.ports import TenantLimits
from modules.harness.services.answer_checks import executed_message
from modules.harness.services.assistant_resolver import AssistantResolver
from modules.harness.services.sub_run import absorb
from modules.harness.services.tool_middleware import ApprovalScope, SubRun, ToolRun, step_detail

log = logging.getLogger("hisar.agent")
TASK_MAX = 8000


class SubTaskResult(BaseModel):
    """Alt görevin tipli sonucu (çerçevenin `response_format`'ı)."""
    summary: str = Field(description="Sonucun kısa özeti")
    findings: list[str] = Field(default_factory=list, description="Bulgular: sayılar, adlar, kaynaklar")
    files: list[str] = Field(default_factory=list, description="Üretilen dosyaların yolları")
    status: Literal["done", "partial", "needs_user"] = Field(default="done")

SubRunner = Callable[..., Awaitable[AgentResult]]


def output_text(sub: AgentResult, limit: int) -> str:
    """Orkestratöre giden sonuç: tipli (model şemayı doldurmadıysa metin özet sayılır). Kaynak adları dahil."""
    structured = sub.structured if isinstance(sub.structured, SubTaskResult) else SubTaskResult(
        summary=sub.answer, status="partial" if not sub.answer.strip() else "done")
    data = structured.model_dump()
    names = list(dict.fromkeys(" › ".join((s.filename, *s.heading_path)) for s in sub.sources))[:8]
    if names:
        data["sources"] = names
    return json.dumps(data, ensure_ascii=False)[:limit]


def scoped_browser(own: Any, shared: SharedSessions | None, assistant: AssistantDefinition, write: str) -> Any:
    """Bu çalıştırmanın tarayıcı görünümü: alt görev kökün oturumunu kapsamıyla. Orkestratörün kökünde tarayıcı
    salt okunur (KY K1): bağlı sistem yazması kökte açık, tarayıcıda yazma çok adımlı iş olarak alt görevde."""
    if shared is not None and shared.browser is not None and assistant.browser:
        return shared.browser.scoped(write=write != "deny" and shared.browser_write)
    if own is not None and assistant.subtasks:
        return own.scoped(write=False)
    return own


@dataclass
class SubTaskTool:
    ctx: RunContext
    run: ToolRun
    collections: tuple[uuid.UUID, ...]
    resolver: AssistantResolver
    limits: TenantLimits
    sub_run: SubRunner                          # motorun `run`'ı
    pausable: bool
    chain: tuple[str, ...]
    deadline: float | None
    resuming: bool
    shared: SharedSessions
    slots: asyncio.Semaphore                    # koşunun alt koşu yuvası, alt asistanla ortak (ADR-087)

    def __post_init__(self) -> None:
        self._started = 0

    def _calls_used(self) -> int:
        """Koşunun bugüne kadarki araç çağrıları (kök ve biten alt görevler); süren paralel alt görev sayılmaz."""
        return sum(1 + len(s.children) for s in self.run.result.steps)

    async def _refused(self, tenant: uuid.UUID) -> str | None:
        """Kurumun Ayarlar'dan koyduğu sınırlar (0 = sınırsız)."""
        most = await self.limits.get(tenant, Limit.SUBTASKS_PER_RUN)
        if most and self._started >= most:
            return f"Bu koşuda alt görev sınırı doldu ({most}); elindekilerle cevap ver."
        calls = await self.limits.get(tenant, Limit.AGENT_TOOL_CALLS_PER_RUN)
        if calls and self._calls_used() >= calls:
            return "Bu koşunun araç çağrısı hakkı doldu; elindekilerle cevap ver."
        budget = await self.limits.get(tenant, Limit.RUN_TOKEN_BUDGET)
        if budget and self.run.result.usage["total_tokens"] >= budget:
            return "Bu koşunun jeton bütçesi doldu; elindekilerle cevap ver."
        return None

    async def __call__(self, args: dict[str, Any], call_id: str = "") -> str | ToolMessage:
        ctx, run, result, approvals = self.ctx, self.run, self.run.result, self.run.approvals
        tenant, assistant, started = ctx.caller.tenant_id, run.assistant, time.monotonic()
        slug, task = str(args.get("skill", "")).strip() or GENERAL, str(args.get("task", "")).strip()[:TASK_MAX]
        expected = str(args.get("expected_output", "")).strip()[:1000]
        skill = next((k for k in assistant.skills if k.slug == slug), None)
        step_name = f"{SUB_TASK_STEP}{slug}"
        shown = {"task": task[:200]} if not ctx.caller.is_embed else {}
        children: tuple[Step, ...] = ()
        error: str | None = None
        wrote = False                               # alt görev yazma yürüttü (YI K6)
        refused = await self._refused(tenant)
        if refused is not None and not self.resuming:
            output, ok, error = refused, False, "failed"
        elif not task or (skill is None and slug != GENERAL):
            names = ", ".join((*(k.slug for k in assistant.skills), GENERAL))
            output, ok, error = f"Araç başarısız: geçerli skill'ler {names}; iş tanımı boş olamaz", False, "failed"
        else:
            self._started += 1
            child = AgentResult(answer="")       # biriken sonuç; her çıkışta köke aktarılır (`absorb`)
            scoped = narrowed(assistant, skill)
            allow_write = browser_write_scope(skill)
            try:
                scope = ApprovalScope(approvals.thread, f"{approvals.prefix}{call_id}/", approvals.slug,
                                      approvals.claimed) if self.pausable else None
                write = self.resolver.sub_write(ctx, replace(scoped, mcp_write=scoped.mcp_write or allow_write),
                                                approvals=scope is not None)
                limit = float(await self.limits.get(tenant, Limit.DELEGATE_TIMEOUT_S))
                if self.deadline is not None:
                    limit = max(1.0, min(limit, self.deadline - time.monotonic()))
                content = task + (f"\n\nBeklenen çıktı: {expected}" if expected else "")
                calls = await self.limits.get(tenant, Limit.AGENT_TOOL_CALLS_PER_RUN)
                calls_left = max(1, calls - self._calls_used()) if calls else None
                async with self.slots:
                    sub = await asyncio.wait_for(self.sub_run(
                        ctx, scoped, [{"role": "user", "content": content}], self.collections, None,
                        write=write, sub=SubRun(
                            depth=1, chain=(*self.chain, assistant.slug), deadline=time.monotonic() + limit,
                            scope=scope, result=child, resuming=self.resuming,
                            shared=replace(self.shared, browser_write=allow_write, calls_left=calls_left),
                            response_format=SubTaskResult)), timeout=limit)
            except GraphInterrupt:
                # Alt görev onay bekliyor: kart kökün; durma yukarı taşınır
                await run.add_step(Step(step_name, shown, True, None, pending=child.pending_action is not None,
                                        children=tuple(child.steps)))
                log.info("agent.tool", extra={"tool": "sub_task", "ok": True,
                                              "pending": child.pending_action is not None})
                if child.pending_action is not None:
                    result.pending_action = child.pending_action
                raise
            except TimeoutError:
                output, ok, error = "Araç başarısız: alt görev zamanında bitmedi", False, "timeout"
            except AppError as exc:
                output, ok, error = f"Araç başarısız: {exc.message}", False, "failed"
            else:
                chars = await self.limits.get(tenant, Limit.SUBTASK_OUTPUT_CHARS)
                output, ok = output_text(sub, chars), True
                if sub.decision is not None:
                    result.decision = sub.decision
            finally:
                absorb(result, child)             # harcama, kullanım ve kayıtlı okumalar köke
            children, wrote = tuple(child.steps), child.executed_write
        await run.add_step(Step(step_name, shown, ok, error, children=children,
                                **step_detail(ctx.caller, output, started)))
        log.info("agent.tool", extra={"tool": "sub_task", "ok": ok})
        rendered = tool_result.render(tool_result.classify(output, failed=not ok), output, None)
        # Yazma yürütüldüyse (hata / zaman aşımıyla bitse de) kökün iletisi işaretli: kökün özeti iddia sayılmaz
        return executed_message(rendered, tool_call_id=call_id, name=SUB_TASK_TOOL) if wrote else rendered

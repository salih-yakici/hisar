"""Harness'in kendi araçları (H20 adım 3): `arac_ara` (ADR-048) ve alt asistan `asistana_sor` (ADR-047, ADR-054).
İkisi de adımını kendisi yazar (`tool_middleware` onlara dokunmaz)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any

from langgraph.errors import GraphInterrupt

from agent_service.domain import tool_result
from agent_service.domain.agent import AgentResult, Step
from agent_service.domain.run_context import RunContext
from agent_service.ports import Gate, TenantLimits
from agent_service.services.assistant_resolver import AssistantResolver
from agent_service.services.run_result import delegate_output
from agent_service.services.tool_middleware import ApprovalScope, ToolRun
from agent_service.services.tool_setup import SEARCH_TOOLS, ToolSetup
from agent_service.services.toolbox import McpBinding
from hisar_core.errors import AppError
from hisar_core.limits import Limit

log = logging.getLogger("hisar.agent")


@dataclass
class SearchTool:
    """`arac_ara`: elde olmayan aracı asistanın bağlantıları içinde arar, bulduklarını bu çalıştırmada kullanılabilir
    yapar (bir sonraki turda modele şemasıyla gider)."""
    ctx: RunContext
    run: ToolRun
    setup: ToolSetup
    spare: dict[str, McpBinding]
    allow: Callable[[list[str]], None]          # izin listesini genişlet (HisarMiddleware.allow)

    async def __call__(self, args: dict) -> str:
        query = " ".join(str(args.get("sorgu", "")).split())[:500]
        found = await self.setup.search_reserve(self.ctx.caller, self.run.assistant, self.spare, query) \
            if query else []
        if found:
            self.run.toolbox.add_mcp({k: self.spare.pop(k) for k in found})
            self.allow(found)
        self.run.result.steps.append(Step(SEARCH_TOOLS, {"sorgu": query}, True, None, count=len(found),
                                          empty=not found))
        await self.run.emit({"type": "step", "tool": SEARCH_TOOLS, "ok": True, "arguments": {"sorgu": query},
                             "count": len(found), **({"empty": True} if not found else {})})
        log.info("agent.tool", extra={"tool": SEARCH_TOOLS, "ok": True, "count": len(found)})
        if not found:
            return "Uygun araç bulunamadı. Elindeki araçlarla devam et ya da yapılamadığını söyle."
        listing = "\n".join(f"- {k}: {(self.run.toolbox.binding(k).description or '')[:200]}" for k in found)
        return f"Şu araçlar artık kullanılabilir (bir sonraki adımda çağırabilirsin):\n{listing}"


SubRun = Callable[..., Awaitable[AgentResult]]


@dataclass
class DelegateTool:
    """Alt asistan: aynı anahtar, aynı kanal; cevabı araç sonucu olarak döner. Yazma önerisi kökün onay kartı olur:
    alt asistanın interrupt'ı LangGraph'ın iç içe grafik mekanizmasıyla kökü durdurur; karar gelince tek
    `Command(resume)` iki seviyeyi de sürer (§15.14)."""
    ctx: RunContext
    run: ToolRun
    delegates: dict[str, str]
    resolver: AssistantResolver
    limits: TenantLimits
    gate: Gate
    sub_run: SubRun                             # motorun `run`'ı (alt asistan aynı motorla)
    pausable: bool                              # kök durdurulabilir (checkpointer var): alt asistan onay isteyebilir
    depth: int
    chain: tuple[str, ...]
    deadline: float | None
    release: Callable[[uuid.UUID], Any]         # kiracı kapısından çıkış (GateLease)
    resuming: bool = False                      # kök kullanıcının kararıyla sürüyor

    def __post_init__(self) -> None:
        self._serial = asyncio.Lock()            # kiracı kapısı doluysa alt asistanlar sırayla (üstün yerinde)
        self._slots: Any = None

    async def __call__(self, args: dict, call_id: str = "") -> str:
        ctx, run, result, approvals = self.ctx, self.run, self.run.result, self.run.approvals
        caller, tenant, assistant = ctx.caller, ctx.caller.tenant_id, run.assistant
        if self._slots is None:
            self._slots = asyncio.Semaphore(max(1, await self.limits.get(tenant, Limit.DELEGATE_PARALLEL_MAX)))
        slug, question = str(args.get("asistan", "")).strip(), str(args.get("soru", "")).strip()[:4000]
        step_name = f"asistan:{slug}"
        shown = {"asistan": slug} if caller.is_embed else {"asistan": slug, "soru": question[:200]}
        sub: AgentResult | None = None
        error: str | None = None
        if slug not in self.delegates or not question:
            output, ok, error = (f"Araç başarısız: geçerli asistanlar {', '.join(self.delegates)}; soru boş olamaz",
                                 False, "failed")
        else:
            # Alt asistan bu aracın içinde iç içe grafik olarak koşar (H20 adım 5): durursa interrupt kökün thread'ine
            # LangGraph ad alanıyla yazılır ve buradan yukarı taşınır; kökün kararıyla (Command(resume)) kaldığı yerden
            # sürer. Kayıt anahtarı: kökün thread'i + çağrı yolu öneki + kökün asistanı.
            child = AgentResult(answer="")
            try:
                sub_assistant, sub_caller, sub_collections = await self.resolver.resolve(
                    caller, slug, {"metadata": {}}, ctx.channel, delegate=True, environment=ctx.environment)
                limit = float(await self.limits.get(tenant, Limit.DELEGATE_TIMEOUT_S))
                if self.deadline is not None:
                    limit = max(1.0, min(limit, self.deadline - time.monotonic()))
                sub_scope = ApprovalScope(approvals.thread, f"{approvals.prefix}{call_id}/", approvals.slug,
                                          approvals.claimed) if self.pausable else None
                async with self._slots:
                    entered = await self.gate.try_enter(tenant, await self.limits.get(tenant,
                                                                                        Limit.AGENT_CONCURRENCY))
                    try:
                        async with (contextlib.nullcontext() if entered else self._serial):
                            sub = await asyncio.wait_for(self.sub_run(
                                replace(ctx, caller=sub_caller), sub_assistant,
                                [{"role": "user", "content": question}], sub_collections, None,
                                write=self.resolver.sub_write(ctx, sub_assistant, sub_scope is not None),
                                depth=self.depth + 1, chain=(*self.chain, assistant.slug),
                                deadline=time.monotonic() + limit, scope=sub_scope, result=child,
                                resuming=self.resuming), timeout=limit)
                    finally:
                        if entered:
                            self.release(tenant)
                for key in result.usage:                  # harcama ve kullanım üst çalıştırmaya
                    result.usage[key] += sub.usage.get(key, 0)
                output, ok = delegate_output(sub), not sub.not_found
                result.recorded.extend(sub.recorded)
                if sub.decision is not None:
                    result.decision = sub.decision
            except GraphInterrupt:
                # Alt asistan onay bekliyor: kart bu (kök) çalıştırmanın; zincir karta yazılır, durma yukarı taşınır
                for key in result.usage:
                    result.usage[key] += child.usage.get(key, 0)
                proposed = child.pending_action
                result.steps.append(Step(step_name, shown, True, None, pending=proposed is not None,
                                         children=tuple(child.steps)))
                await run.emit({"type": "step", "tool": step_name, "ok": True, "arguments": shown,
                                **({"pending": True} if proposed else {})})
                log.info("agent.tool", extra={"tool": "delegate", "ok": True, "pending": proposed is not None})
                if proposed is not None:
                    result.pending_action = replace(proposed, via=(slug, *proposed.via))
                raise
            except TimeoutError:
                output, ok, error = "Araç başarısız: alt asistan zamanında cevap vermedi", False, "timeout"
            except AppError as exc:
                output, ok, error = f"Araç başarısız: {exc.message}", False, "failed"
        children = tuple(sub.steps) if sub is not None else ()
        result.steps.append(Step(step_name, shown, ok, error, children=children))
        await run.emit({"type": "step", "tool": step_name, "ok": ok, "arguments": shown,
                        **({"error": error} if error else {})})
        log.info("agent.tool", extra={"tool": "delegate", "ok": ok})
        return tool_result.render(tool_result.classify(output, failed=not ok), output, None)

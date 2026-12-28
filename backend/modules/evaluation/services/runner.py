"""Değerlendirme koşusu (ADR-024, ADR-047): işçide soru soru asistanı çağırır, yargıca sorar, kesin ve ajan
kontrollerini uygular, sonucu hemen yazar — işçi yeniden başlarsa kaldığı yerden devam eder. İptal soru aralarında
denetlenir. Yan yana koşuda (IAK) iki kol birlikte yürür ve birlikte biter. Sorular, cevaplar ve gerekçeler
loglanmaz (ANAYASA §7.7).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.evaluation.contract import ACTIVE, AssistantProbe, CaseResult, EvalCase, EvalRun, RunStatus, Verdict
from modules.evaluation.domain.checks import agent_checks, checks, passed
from modules.evaluation.domain.judge import JUDGE_SYSTEM, judge_prompt, parse_judgement
from modules.evaluation.ports import EvalScope
from modules.evaluation.services.arms import Draft, run_principal
from modules.studio.contract import Definition

log = logging.getLogger("hisar.eval")

RATE_RETRY_S = 15.0
RATE_RETRIES = 8
# Bu hatalar her soruda tekrarlanır: koşu durur (asistan silindi, kurum askıda, taslak geçersiz)
_FATAL = {"not_found", "assistant_not_found", "tenant_not_active", "forbidden", "validation_error",
          "tool_limit_reached", "collection_not_found", "invalid_api_key"}


class EvalRunner:
    """İşçide tek koşu (yan yana koşuda iki kol). Her soru ayrı işlemde yazılır."""

    def __init__(self, scope: EvalScope, probe: AssistantProbe,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self._scope, self._probe, self._sleep = scope, probe, sleep

    async def execute(self, tenant_id: UUID, run_id: UUID) -> RunStatus:
        async with self._scope(tenant_id) as unit:
            arms = await unit.evals.run_group(run_id, lock=True)
            if not arms or any(r.status not in ACTIVE for r in arms):
                return arms[0].status if arms else RunStatus.FAILED
            for run in arms:
                await unit.evals.set_status(run.id, RunStatus.RUNNING)
            cases = await unit.evals.run_cases(run_id)
            done = {(run.id, r.position, r.attempt) for run in arms for r in await unit.evals.results(run.id)}
            tools = [{k: t[k] for k in ("connection", "tool", "description", "input_schema")}
                     for t in await unit.evals.mock_tools(arms[0].assistant_id)]
        actor = run_principal(tenant_id, arms[0].actor)
        drafts = {run.id: _draft(run) for run in arms}
        try:
            # DG: set `repeats` kez; tekrarlar dalgalanmayı (bazen geçen, bazen kalan soru) görünür kılar
            for attempt in range(arms[0].repeats):
                for position, case in enumerate(cases):
                    # Hep aynı kol önce sorulsa öteki önbellekten yararlanırdı: sıra soru ve tekrarla dönüşür
                    for run in arms if (position + attempt) % 2 == 0 else reversed(arms):
                        if (run.id, position, attempt) in done:
                            continue
                        if await self._status(tenant_id, run_id) is RunStatus.CANCELLED:
                            return RunStatus.CANCELLED
                        result = await self._evaluate(actor, run.assistant_id, drafts[run.id], position, case,
                                                      run.version, tools)
                        async with self._scope(tenant_id) as unit:
                            await unit.evals.add_result(run.id, replace(result, attempt=attempt))
        except AppError as exc:
            log.warning("eval.run_failed", extra={"run_id": str(run_id), "code": exc.code})
            await self._finish(tenant_id, run_id, RunStatus.FAILED, exc.code)
            return RunStatus.FAILED
        await self._finish(tenant_id, run_id, RunStatus.DONE)
        return RunStatus.DONE

    async def _evaluate(self, actor: Principal, assistant_id: UUID, draft: Draft | None,
                        position: int, case: EvalCase, version: int | None = None,
                        tools: list[dict[str, Any]] | None = None) -> CaseResult:
        # Bağlı sistem yanıtları kayıttan (ADR-047): koşu dış sisteme gitmez
        eval_data = {"tools": tools or [],
                     "mocks": [{"tool": m.tool, "args": m.args or None, "response": m.response, "is_error": m.is_error}
                               for m in case.mocks]}
        try:
            reply, duration = await self._retrying(
                lambda: _timed(self._probe.ask(actor, assistant_id, case.question, draft, version, eval_data)))
        except AppError as exc:
            if exc.code in _FATAL:
                raise
            return _error_result(position, case, f"Asistan cevap veremedi ({exc.code})")
        sources = list(reply.sources)
        steps = list(reply.steps)
        agent = agent_checks(case, steps, reply.answer, reply.tokens) if case.agentic or case.mocks else None
        c = checks(case, reply.answer, sources)
        if case.judged:
            verdict, reason = await self._judge(actor, case, reply.answer)
        else:   # yalnızca ajan beklentisi: yargıç yok, karar ajan kontrollerinden
            ok = agent is not None and False not in (agent.tools_ok, agent.behavior_ok, agent.budget_ok)
            verdict, reason = (Verdict.CORRECT if ok else Verdict.INCORRECT), "Ajan kontrolleri"
        notes = (*c.notes, *(agent.notes if agent else ()))
        reason = " ".join(filter(None, [reason, *(f"({n})" for n in notes)]))
        return CaseResult(position, case.id, case.question, case.expected, case.refuse, reply.answer, verdict,
                          reason, c.must_include_ok, c.source_ok, c.refuse_ok, passed(verdict, c, refuse=case.refuse,
                                                                                      agent=agent),
                          tuple(sources), duration, reply.tokens, tuple(steps),
                          agent.tools_ok if agent else None, agent.behavior_ok if agent else None,
                          agent.budget_ok if agent else None, agent.step_count if agent else len(steps),
                          tuple(notes), problems=reply.problems)

    async def _judge(self, actor: Principal, case: EvalCase, answer: str) -> tuple[Verdict, str]:
        for _ in range(2):                     # okunamayan yargıç cevabı bir kez yeniden sorulur
            try:
                raw = await self._retrying(lambda: self._probe.judge(actor, JUDGE_SYSTEM, judge_prompt(case, answer)))
            except AppError as exc:
                if exc.code in _FATAL:
                    raise
                return Verdict.ERROR, f"Yargıç cevap veremedi ({exc.code})"
            parsed = parse_judgement(raw)
            if parsed:
                return parsed
        return Verdict.ERROR, "Yargıç cevabı okunamadı"

    async def _retrying[T](self, call: Callable[[], Awaitable[T]]) -> T:
        """Dakikalık asistan sınırı (portal sohbetiyle ortak) dolarsa bekleyip yeniden dener."""
        for attempt in range(RATE_RETRIES + 1):
            try:
                return await call()
            except AppError as exc:
                if exc.code != "rate_limited" or attempt == RATE_RETRIES:
                    raise
                await self._sleep(RATE_RETRY_S)
        raise AssertionError("ulaşılamaz")

    async def _status(self, tenant_id: UUID, run_id: UUID) -> RunStatus | None:
        async with self._scope(tenant_id) as unit:
            run = await unit.evals.run(run_id)
        return run.status if run else None

    async def abort(self, tenant_id: UUID, run_id: UUID) -> None:
        """Beklenmeyen hata: koşu failed (`internal_error`); ayrıntı logda."""
        await self._finish(tenant_id, run_id, RunStatus.FAILED, "internal_error")

    async def _finish(self, tenant_id: UUID, run_id: UUID, status: RunStatus, error: str | None = None) -> None:
        async with self._scope(tenant_id) as unit:
            for run in await unit.evals.run_group(run_id, lock=True):
                if run.status in ACTIVE:                     # iptal edildiyse iptal kalır
                    await unit.evals.set_status(run.id, status, error)


def _draft(run: EvalRun) -> Draft | None:
    if not run.draft:
        return None
    return Definition.from_dict(run.draft["definition"]), [UUID(c) for c in run.draft["collection_ids"]]


async def _timed[T](call: Awaitable[T]) -> tuple[T, int]:
    """Yalnızca bu denemenin süresi (ms): dakikalık sınır beklemesi cevabın süresi değildir."""
    started = time.monotonic()
    return await call, round((time.monotonic() - started) * 1000)


def _error_result(position: int, case: EvalCase, reason: str) -> CaseResult:
    return CaseResult(position, case.id, case.question, case.expected, case.refuse, "", Verdict.ERROR, reason,
                      None, None, None, False)

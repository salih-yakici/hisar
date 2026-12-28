"""evaluation koşu başlatmanın sırası (DKD; ANAYASA §9 sözleşme testi), yalnızca Postgres: ilk başlatma satırlarını
yazıp işlemini açık tutarken ikincisi gelir. İkinci istek bekler ve "aynı anda tek koşu" ile günlük hakkı ilkinin
sonucuna göre denetler; hatayla biten işlem kilidi bırakır, başka kurum beklemez."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text

from apps.portal_api.adapters.evaluation import eval_scope
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.evaluation.adapters.pg_evals import LOCK_CLASS
from modules.evaluation.contract import EVAL_WORKFLOW, EvalCase
from modules.evaluation.services.evaluation_service import EvaluationService
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from tests.contracts.conversations.support import audit_actions
from tests.contracts.evaluation.test_evaluations import _limit, ev  # noqa: F401  (aynı fikstür)

pytestmark = pytest.mark.parametrize("ev", ["postgres"], indirect=True)
WAIT_S = 20


class OpenStart:
    """Satırlarını yazmış, işlemi `finish`'e kadar açık kalan başlatma."""

    def __init__(self, ev, assistant_id) -> None:  # noqa: F811
        self._written, self._release, self._fail = asyncio.Event(), asyncio.Event(), False

        @asynccontextmanager
        async def held(tenant_id):
            async with ev.side.scope(tenant_id) as uow:
                yield uow
                self._written.set()
                await self._release.wait()
                if self._fail:
                    raise RuntimeError("işlem geri alınır")
        svc = EvaluationService(eval_scope(held, AssistantFactsAdapter), None, None, None, "portal-api")
        self._task = asyncio.create_task(svc.start(ev.side.actor(), assistant_id))

    async def written(self) -> OpenStart:
        await asyncio.wait_for(self._written.wait(), WAIT_S)
        return self

    async def finish(self, *, fail: bool = False):
        self._fail = fail
        self._release.set()
        return (await asyncio.gather(self._task, return_exceptions=True))[0]


async def _waits_or_ends(ev, task: asyncio.Task) -> None:  # noqa: F811
    """İkinci istek kilitte bekleyene ya da (kilit yoksa) bitene kadar."""
    waiting = text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND classid = :c AND NOT granted")
    async with asyncio.timeout(WAIT_S), ev.side.sessions() as s:
        while not task.done() and not (await s.execute(waiting, {"c": LOCK_CLASS})).scalar_one():
            await asyncio.wait({task}, timeout=0.02)


async def _ready(ev, tenant=None):  # noqa: F811
    a = await ev.made.new(tenant)
    await ev.svc.replace_cases(ev.side.actor(tenant), a.id, [EvalCase("Soru?", max_steps=5)])
    return a


async def _second_start(ev, first_assistant, second_assistant, *, first_fails: bool = False):  # noqa: F811
    first = await OpenStart(ev, first_assistant.id).written()
    second = asyncio.create_task(ev.svc.start(ev.side.actor(), second_assistant.id))
    try:
        await _waits_or_ends(ev, second)
    finally:
        await first.finish(fail=first_fails)
    return (await asyncio.gather(second, return_exceptions=True))[0]


async def _assert_only_first(ev, assistant) -> None:  # noqa: F811
    side = ev.side
    assert len(await ev.svc.runs(side.actor(), assistant.id)) == 1 and len(side.queued(EVAL_WORKFLOW)) == 1
    assert (await audit_actions(side, side.acme)).count("assistant.eval_started") == 1


async def test_same_assistant_starts_once(ev):  # noqa: F811
    a = await _ready(ev)
    refused = await _second_start(ev, a, a)
    assert isinstance(refused, AppError) and (refused.code, refused.status) == ("eval_run_active", 409)
    await _assert_only_first(ev, a)


async def test_daily_limit_holds_across_assistants(ev):  # noqa: F811
    a, b = await _ready(ev), await _ready(ev)
    await _limit(ev.side, Limit.EVAL_RUNS_PER_DAY, 1)
    refused = await _second_start(ev, a, b)
    assert isinstance(refused, AppError) and (refused.code, refused.status) == ("eval_run_limit_reached", 429)
    assert await ev.svc.runs(ev.side.actor(), b.id) == []
    await _assert_only_first(ev, a)


async def test_failed_start_releases_the_next_one(ev):  # noqa: F811
    a = await _ready(ev)
    run = await _second_start(ev, a, a, first_fails=True)
    assert [r.id for r in await ev.svc.runs(ev.side.actor(), a.id)] == [run.id]


async def test_other_tenant_does_not_wait(ev):  # noqa: F811
    side = ev.side
    a, foreign = await _ready(ev), await _ready(ev, side.globex)
    first = await OpenStart(ev, a.id).written()
    try:
        run = await asyncio.wait_for(ev.svc.start(side.actor(side.globex), foreign.id), WAIT_S)
    finally:
        await first.finish()
    assert run.assistant_id == foreign.id

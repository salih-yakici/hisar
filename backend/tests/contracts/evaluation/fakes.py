"""evaluation sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının anlamıyla aynı."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.evaluation.contract import ACTIVE, EVAL_WORKFLOW, EvalRun, LastEval, RunStatus
from modules.evaluation.domain.cases import clean_cases, norm
from tests.contracts.core.fakes import queued

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


@dataclass
class EvalWorld:
    """Sahtenin durumu (portal sahte dünyasında aynı alanlar)."""
    eval_cases: dict = field(default_factory=dict)
    eval_runs: dict = field(default_factory=dict)
    eval_results: dict = field(default_factory=dict)


class FakeEvalStore:
    """`EvalStore` (sözleşmedeki `EvalRecords` dahil): kiracıya süzülü (RLS gibi); listeler yerinde değiştirilmez
    (geri alma kopyası bozulmasın). Durum `world` nesnesinde (portal sahte dünyası ya da `EvalWorld`)."""

    def __init__(self, world, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def cases(self, assistant_id):
        return list(self._w.eval_cases.get((self._t, assistant_id), []))

    async def replace_cases(self, assistant_id, cases):
        existing = {c.id for c in self._w.eval_cases.get((self._t, assistant_id), [])}
        self._w.eval_cases[(self._t, assistant_id)] = [replace(c, id=c.id if c.id in existing else uuid4())
                                                        for c in cases]

    async def add_case(self, assistant_id, case, limit):
        existing = await self.cases(assistant_id)
        if any(norm(c.question) == norm(case.question) for c in existing):
            raise AppError("eval_case_duplicate", 409, "Bu soru değerlendirme setinde zaten var")
        await self.replace_cases(assistant_id, clean_cases([*existing, replace(case, id=None)], limit))
        return await self.cases(assistant_id)

    async def assistant_ids(self):
        ids = {a for (t, a), cases in self._w.eval_cases.items() if t == self._t and cases}
        ids |= {r.assistant_id for t, r, _ in self._w.eval_runs.values() if t == self._t}
        ids |= {a for (t, a), tools in self._w.__dict__.get("mock_tools", {}).items() if t == self._t and tools}
        return ids

    async def create_run(self, assistant_id, actor, cases, draft, fingerprint=None, target="draft", version=None,
                         repeats=1):
        run = EvalRun(uuid4(), assistant_id, RunStatus.QUEUED, draft, actor, len(cases) * repeats,
                      created_at=datetime.now(UTC), target=target, version=version, repeats=repeats)
        self._w.eval_runs[run.id] = (self._t, run, list(cases))
        self._w.__dict__.setdefault("eval_fingerprints", {})[run.id] = fingerprint
        return run.id

    async def latest_done(self, assistant_id):
        done = [r for t, r, _ in self._w.eval_runs.values()
                if t == self._t and r.assistant_id == assistant_id and r.status == RunStatus.DONE]
        if not done:
            return None
        last = max(done, key=lambda r: r.finished_at or r.created_at)
        return LastEval(round(100 * last.passed / last.total) if last.total else 0,
                        self._w.__dict__.get("eval_fingerprints", {}).get(last.id), last.finished_at)

    def _get(self, run_id):
        entry = self._w.eval_runs.get(run_id)
        return entry if entry and entry[0] == self._t else None

    async def run(self, run_id, *, lock=False):
        entry = self._get(run_id)
        return entry[1] if entry else None

    async def latest_done_matching(self, assistant_id, fingerprint):
        prints = self._w.__dict__.get("eval_fingerprints", {})
        done = [r for t, r, _ in self._w.eval_runs.values() if t == self._t and r.assistant_id == assistant_id
                and r.status == RunStatus.DONE and prints.get(r.id) == fingerprint]
        return max(done, key=lambda r: r.finished_at or r.created_at) if done else None

    async def run_cases(self, run_id):
        entry = self._get(run_id)
        return list(entry[2]) if entry else []

    async def runs(self, assistant_id, limit):
        mine = [r for t, r, _ in self._w.eval_runs.values() if t == self._t and r.assistant_id == assistant_id]
        return sorted(mine, key=lambda r: r.created_at, reverse=True)[:limit]

    async def active_run(self, assistant_id):
        return next((r for r in await self.runs(assistant_id, 1000) if r.status in ACTIVE), None)

    async def runs_since(self, hours):
        return sum(t == self._t for t, _, _ in self._w.eval_runs.values())

    async def set_status(self, run_id, status, error=None):
        entry = self._get(run_id)
        if entry:
            now = datetime.now(UTC)
            run = replace(entry[1], status=status, error=error or entry[1].error,
                          started_at=entry[1].started_at or (now if status.value == "running" else None),
                          finished_at=now if status.value in ("done", "failed", "cancelled") else None)
            self._w.eval_runs[run_id] = (entry[0], run, entry[2])

    async def results(self, run_id):
        rows = list(self._w.eval_results.get(run_id, [])) if self._get(run_id) else []
        return sorted(rows, key=lambda r: (r.position, r.attempt))                 # PgEvalStore: ORDER BY

    async def add_result(self, run_id, result):
        entry = self._get(run_id)
        current = self._w.eval_results.get(run_id, [])
        if not entry or any((r.position, r.attempt) == (result.position, result.attempt) for r in current):
            return
        self._w.eval_results[run_id] = current + [result]
        run = entry[1]
        ok, partial = result.passed, (not result.passed and result.verdict.value == "partial")
        run = replace(run, done=run.done + 1, passed=run.passed + ok, partial=run.partial + partial,
                      failed=run.failed + (not ok and not partial))
        self._w.eval_runs[run_id] = (entry[0], run, entry[2])

    async def mock_tools(self, assistant_id):
        items = self._w.__dict__.get("mock_tools", {}).get((self._t, assistant_id), {})
        return [items[k] for k in sorted(items)]                                   # PgEvalStore: ORDER BY

    async def save_mock_tools(self, assistant_id, tools):
        store = self._w.__dict__.setdefault("mock_tools", {}).setdefault((self._t, assistant_id), {})
        for t in tools:
            store[(t["connection"], t["tool"])] = {**t, "recorded_at": datetime.now(UTC)}


class FakeEvalQueue:
    """Değerlendirme işleri (`world.jobs` üzerinde görünüm)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    @property
    def jobs(self) -> list[tuple[UUID, UUID]]:
        return queued(self._w, EVAL_WORKFLOW, UUID, UUID)

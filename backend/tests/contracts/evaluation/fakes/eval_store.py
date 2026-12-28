"""evaluation sözleşme sahtesi: `FakeEvalStore` (paket: `tests/contracts/evaluation/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.evaluation.contract import ACTIVE, EvalRun, LastEval, RunStatus
from modules.evaluation.domain.cases import clean_cases, norm
from modules.evaluation.domain.estimate import JobCost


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
                         repeats=1, base_for_run_id=None):
        run = EvalRun(uuid4(), assistant_id, RunStatus.QUEUED, draft, actor, len(cases) * repeats,
                      created_at=datetime.now(UTC), target=target, version=version, repeats=repeats, fingerprint=fingerprint,
                      base_for_run_id=base_for_run_id)
        self._w.eval_runs[run.id] = (self._t, run, list(cases))
        self._w.__dict__.setdefault("eval_fingerprints", {})[run.id] = fingerprint
        return run.id

    async def latest_done(self, assistant_id):
        done = [r for t, r, _ in self._w.eval_runs.values()
                if t == self._t and r.assistant_id == assistant_id and r.status == RunStatus.DONE
                and r.base_for_run_id is None]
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
        # PgEvalStore: iki kol aynı işlemde yazılır, created_at eşit; taban kol sonra
        at = {r.id: r.created_at for r in mine}
        return sorted(mine, key=lambda r: (at.get(r.base_for_run_id, r.created_at), r.base_for_run_id is None),
                      reverse=True)[:limit]

    async def scored_runs(self, assistant_id, limit):
        return [r for r in await self.runs(assistant_id, 1000)
                if r.status == RunStatus.DONE and r.draft is None and r.base_for_run_id is None][:limit]

    async def run_group(self, run_id, *, lock=False):
        run = await self.run(run_id)
        if run is None:
            return []
        form = run.base_for_run_id or run_id
        mine = [r for t, r, _ in self._w.eval_runs.values() if t == self._t]
        return [r for r in mine if r.id == form] + [r for r in mine if r.base_for_run_id == form]

    async def job_costs(self, assistant_id, limit):
        forms = [r for r in await self.runs(assistant_id, 1000)
                 if r.status == RunStatus.DONE and r.base_for_run_id is None]
        jobs = []
        for form in sorted(forms, key=lambda r: r.finished_at, reverse=True)[:limit]:
            rows = [x for arm in await self.run_group(form.id) for x in await self.results(arm.id)]
            wall = (form.finished_at - (form.started_at or form.finished_at)).total_seconds()
            tokens = [r.tokens for r in rows if r.tokens]
            jobs.append(JobCost(round(wall * 1000), len(rows), sum(tokens) / len(tokens) if tokens else None))
        return jobs

    async def lock_starts(self):
        """Sahte kapsamda eşzamanlı işlem yok; kilit yalnızca Postgres'te denetlenir (test_start_lock.py)."""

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

"""harness sözleşme sahtesi: `FakeTasks` (paket: `tests/contracts/harness/fakes/__init__.py`)."""
from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from tests.contracts.core.fakes import now

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


class FakeTasks:
    """TaskRepository (OT O1): görevler `agent_tasks`, koşuları `task_runs` (görev, durum, zaman, koşu kimliği)."""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    def _all(self):
        return self._w.__dict__.setdefault("agent_tasks", {})

    def _mine(self):
        return {i: t for i, (tid, t) in self._all().items() if tid == self._t}

    async def all(self):
        return sorted(self._mine().values(), key=lambda t: t.created_at)

    async def get(self, task_id):
        return self._mine().get(task_id)

    async def create(self, draft, owner_subject):
        from modules.harness.domain.tasks import AgentTask
        task = AgentTask(uuid4(), draft.name, draft.assistant_id, draft.instructions, draft.cron, owner_subject,
                         draft.notify, True, None, None, None, now(), draft.level,
                         email_result=draft.email_result)
        self._all()[task.id] = (self._t, task)
        return task

    async def update(self, task_id, draft):
        from dataclasses import replace
        if task_id not in self._mine():
            return None
        task = replace(self._mine()[task_id], name=draft.name, assistant_id=draft.assistant_id,
                       instructions=draft.instructions, cron=draft.cron, notify=draft.notify, level=draft.level,
                       email_result=draft.email_result)
        self._all()[task_id] = (self._t, task)
        return task

    async def delete(self, task_id):
        if task_id in self._mine():
            del self._all()[task_id]

    async def autonomy_history(self, task_id, days, answer_s):
        """(kademe 3'e çıkış, iniş, onaysız yazma, başarısız): testler `world.autonomy_history` ile verir."""
        from datetime import timedelta
        default = (now() - timedelta(days=60), 0, 50, 0)
        return self._w.__dict__.get("autonomy_history", {}).get(task_id, default)

    async def full_autonomy(self):
        return self._w.__dict__.get("full_autonomy", {}).get(self._t, False)

    async def set_full_autonomy(self, *, on, actor):
        self._w.__dict__.setdefault("full_autonomy", {})[self._t] = on

    async def memory(self, task_id):
        return list(self._w.__dict__.get("task_memory", {}).get(task_id, []))

    async def forget(self, task_id, key=None):
        rows = self._w.__dict__.setdefault("task_memory", {}).get(task_id, [])
        keep = [r for r in rows if key is not None and r[0] != key]
        self._w.task_memory[task_id] = keep
        return len(rows) - len(keep)

    async def weekly(self, owner_subject, answer_s):
        rows = self._w.__dict__.get("task_weekly", {}).get(self._t, [])
        return [r for r in rows if owner_subject is None or r[0] == owner_subject]

    async def reset_thread(self, task_id, runs=False):
        self._w.__dict__.setdefault("reset_threads", []).append(task_id)

    async def set_level(self, task_id, level, lowered_reason=None):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], level=level, lowered_reason=lowered_reason))

    async def set_enabled(self, task_id, *, enabled, reason):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], enabled=enabled,
                                                 paused_reason=None if enabled else reason))
        # gerçek SQL gibi: açılış / durdurma güncelleme zamanıdır, hata serisi ondan sonraki koşularla sayılır
        self._w.__dict__.setdefault("task_reset_at", {})[task_id] = len(self._runs(task_id))

    async def record_fire(self, task_id, run_id):
        from dataclasses import replace
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], last_run_id=run_id, last_run_at=now()))

    async def count(self):
        return len(self._mine())

    def _runs(self, task_id=None):
        return [r for r in self._w.__dict__.setdefault("task_runs", [])
                if r["tenant"] == self._t and (task_id is None or r["task"] == task_id)]

    async def recent_statuses(self, task_id, n):
        since = self._w.__dict__.get("task_reset_at", {}).get(task_id, 0)
        return [r["status"] for r in reversed(self._runs(task_id)[since:])][:n]

    async def runs_today(self, timezone):
        return len(self._runs())

    async def set_trigger(self, task_id, secret_enc, url_hash):
        from dataclasses import replace
        trigger = "signed" if secret_enc else "secret_url" if url_hash else "none"
        self._w.__dict__.setdefault("task_triggers", {})[task_id] = (secret_enc, url_hash)
        self._all()[task_id] = (self._t, replace(self._mine()[task_id], trigger=trigger))

    async def trigger_credentials(self, task_id):
        if task_id not in self._mine():
            return None, None
        return self._w.__dict__.get("task_triggers", {}).get(task_id, (None, None))

    async def count_owned(self, owner_subject):
        return sum(1 for t in self._mine().values() if t.owner_subject == owner_subject)

    async def awaiting(self, owner_subject):
        from modules.harness.domain.tasks import TaskApproval
        out = []
        for r in self._runs():
            task = self._mine().get(r["task"])
            if task and r["status"] == "interrupted" and r.get("action") and (
                    owner_subject is None or task.owner_subject == owner_subject):
                out.append(TaskApproval(r["id"], task.id, task.name, r["action"], r["at"]))
        return out

    def _events(self):
        return self._w.__dict__.setdefault("task_events", {})

    async def add_event(self, task_id, body, idempotency_key):
        for eid, (tid, task, _body, key) in self._events().items():
            if tid == self._t and task == task_id and key and key == idempotency_key:
                return eid, False
        eid = uuid4()
        self._events()[eid] = (self._t, task_id, body, idempotency_key)
        return eid, True

    async def event(self, event_id):
        hit = self._events().get(event_id)
        return hit[2] if hit and hit[0] == self._t else None

    async def run_answer(self, task_id, run_id):
        return next((r.get("answer") for r in self._runs(task_id) if r["id"] == run_id and r["status"] == "success"),
                    None)

    async def run_record(self, task_id, run_id):
        return self._w.__dict__.get("task_run_records", {}).get((task_id, run_id))

    async def history(self, task_id, limit):
        from modules.harness.domain.tasks import TaskRun
        return [TaskRun(r["id"], r["status"], r["at"], None, r.get("answer"), None, 0)
                for r in reversed(self._runs(task_id))][:limit]

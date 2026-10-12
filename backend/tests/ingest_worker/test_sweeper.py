import uuid
from contextlib import asynccontextmanager

from ingest_worker.ports import SweepCandidate
from ingest_worker.services.sweeper import Sweeper

T = uuid.uuid4()


class Jobs:
    def __init__(self, candidates, existing):
        self.candidates, self._existing = candidates, existing
        self.failed, self.pending = [], []

    async def sweep_candidates(self, stuck_after, pending_after):
        return self.candidates

    async def purge_assistant_runs(self, older_than):
        return 0

    async def purge_conversations(self, older_than):
        self.conversation_ttls = [*getattr(self, "conversation_ttls", []), older_than]
        return 0

    async def purge_idempotency(self, older_than):
        return 4

    async def purge_pending_attachments(self, older_than):
        return 0

    async def purge_agent_checkpoints(self, older_than):
        return 0

    async def purge_api_runs(self, older_than):
        self.api_run_ttls = getattr(self, "api_run_ttls", []) + [older_than]
        return 0

    async def purge_sandbox_rows(self):
        self.sandbox_rows = getattr(self, "sandbox_rows", 0) + 1
        return 0

    async def fail(self, doc, code):
        self.failed.append((doc.id, code))

    async def back_to_pending(self, doc):
        self.pending.append(doc.id)

    async def existing(self, ids):
        return {i: self._existing[i] for i in ids if i in self._existing}


class Store:
    def __init__(self, objects):
        self.objects, self.deleted = objects, []

    async def document_objects(self, tenant_id):
        return self.objects

    async def delete(self, keys):
        self.deleted += keys

    async def sandbox_expired(self, prefix, older_than):
        self.sandbox_asked = getattr(self, "sandbox_asked", []) + [(prefix.split("/")[0], older_than)]
        return [f"{prefix}eski"]

    async def delete_sandbox(self, keys):
        self.sandbox_deleted = getattr(self, "sandbox_deleted", []) + keys


class Queue:
    def __init__(self):
        self.jobs = []

    async def enqueue(self, tenant_id, document_id, version):
        self.jobs.append((tenant_id, document_id, version))


class Directory:
    async def tenant_ids(self):
        return [T]


def _sweeper(jobs, store, queue):
    @asynccontextmanager
    async def scope(tenant_id):
        yield jobs
    return Sweeper(Directory(), scope, store, queue, max_attempts=3)


async def test_requeues_stuck_and_pending_and_times_out_exhausted():
    stuck, waiting, dead = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    c = uuid.uuid4()
    jobs = Jobs([SweepCandidate(stuck, c, 2, "processing", 1), SweepCandidate(waiting, c, 1, "pending", 0),
                 SweepCandidate(dead, c, 1, "processing", 3)], {})
    queue = Queue()
    report = await _sweeper(jobs, Store({}), queue).run()
    assert queue.jobs == [(T, stuck, 2), (T, waiting, 1)] and jobs.pending == [stuck]
    assert jobs.failed == [(dead, "processing_timeout")]
    assert (report.requeued, report.timed_out, report.idempotency_purged) == (2, 1, 4)


async def test_orphan_objects():
    c = uuid.uuid4()
    gone, ready, processing = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    key = lambda d, v: f"t/{T}/c/{c}/d/{d}/v{v}"  # noqa: E731
    store = Store({
        gone: (c, [key(gone, 1)]),                                      # doküman silinmiş
        ready: (c, [key(ready, 1), key(ready, 2), key(ready, 3)]),      # v3 yarım yükleme, v1 eski
        processing: (c, [key(processing, 1), key(processing, 2)]),      # v2 işleniyor: v1 aranır, kalır
    })
    jobs = Jobs([], {ready: (2, "ready"), processing: (2, "processing")})
    report = await _sweeper(jobs, store, Queue()).run()
    assert sorted(store.deleted) == sorted([key(gone, 1), key(ready, 1), key(ready, 3)])
    assert report.orphan_objects == 3


async def test_conversations_are_purged_with_each_tenants_retention():
    """ADR-032: konuşma saklama süresi kurumun kısıtından (kurum bazında farklı olabilir)."""
    from contextlib import asynccontextmanager
    from datetime import timedelta

    from hisar_core.limits import Limit

    class Limits:
        async def effective(self, tenant_id):
            return {Limit.CONVERSATION_RETENTION_DAYS: 30, Limit.CHAT_ATTACHMENT_RAW_TTL_H: 24,
                    Limit.SANDBOX_OUTPUT_RETENTION_DAYS: 7, Limit.API_RUN_RETENTION_DAYS: 30,
                    Limit.SANDBOX_WORKSPACE_TTL_MIN: 1440}

    jobs = Jobs([], {})

    @asynccontextmanager
    async def scope(tenant_id):
        yield jobs

    store = Store({})
    report = await Sweeper(Directory(), scope, store, Queue(), max_attempts=3, limits=Limits()).run()
    assert jobs.conversation_ttls and set(jobs.conversation_ttls) == {timedelta(days=30)}
    # Sandbox dosyaları (ADR-042): ham ek 24 sa, üretilen dosya 7 gün; kayıtlar da temizlenir
    assert ("attachments", timedelta(hours=24)) in store.sandbox_asked
    assert ("generated", timedelta(days=7)) in store.sandbox_asked
    assert ("workspaces", timedelta(minutes=1440)) in store.sandbox_asked      # ADR-053
    assert report.sandbox_purged == len(store.sandbox_deleted) > 0 and jobs.sandbox_rows >= 1
    assert jobs.api_run_ttls == [timedelta(days=30)]

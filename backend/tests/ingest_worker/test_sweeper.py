"""ingest-worker'ın zamanlanmış işleri (H17): doküman nesnesi süpürmesi (knowledge), konuşma saklama
(conversations), sandbox nesne süpürmesi (sandbox) — sahte port'larla. Takılı iş kurtarma DBOS'un; burada yok."""
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

from hisar_core.limits import Limit
from ingest_worker.services.object_sweep import DocumentObjectSweep
from ingest_worker.workflows.conversations.retention import ConversationRetention
from ingest_worker.workflows.sandbox.objects import SandboxObjectSweep

T = uuid.uuid4()


class Jobs:
    def __init__(self, existing):
        self._existing = existing

    async def existing(self, ids):
        return {i: self._existing[i] for i in ids if i in self._existing}


class Store:
    def __init__(self, objects):
        self.objects, self.deleted, self.sandbox_asked, self.sandbox_deleted = objects, [], [], []

    async def document_objects(self, tenant_id):
        return self.objects

    async def delete(self, keys):
        self.deleted += keys

    async def sandbox_expired(self, prefix, older_than):
        self.sandbox_asked.append((prefix.split("/")[0], older_than))
        return [f"{prefix}eski"]

    async def delete_sandbox(self, keys):
        self.sandbox_deleted += keys


class Directory:
    async def tenant_ids(self):
        return [T]


class Limits:
    async def effective(self, tenant_id):
        return {Limit.CONVERSATION_RETENTION_DAYS: 30, Limit.CHAT_ATTACHMENT_RAW_TTL_H: 24,
                Limit.SANDBOX_OUTPUT_RETENTION_DAYS: 7, Limit.SANDBOX_WORKSPACE_TTL_MIN: 1440}


def _scope(value):
    @asynccontextmanager
    async def scope(tenant_id):
        yield value
    return scope


async def test_orphan_objects():
    c = uuid.uuid4()
    gone, ready, processing = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    key = lambda d, v: f"t/{T}/c/{c}/d/{d}/v{v}"  # noqa: E731
    store = Store({
        gone: (c, [key(gone, 1)]),                                      # doküman silinmiş
        ready: (c, [key(ready, 1), key(ready, 2), key(ready, 3)]),      # v3 yarım yükleme, v1 eski
        processing: (c, [key(processing, 1), key(processing, 2)]),      # v2 işleniyor: v1 aranır, kalır
    })
    jobs = Jobs({ready: (2, "ready"), processing: (2, "processing")})
    assert await DocumentObjectSweep(Directory(), _scope(jobs), store).run() == 3
    assert sorted(store.deleted) == sorted([key(gone, 1), key(ready, 1), key(ready, 3)])


async def test_conversations_are_purged_with_each_tenants_retention():
    """ADR-032: konuşma saklama süresi kurumun kısıtından (kurum bazında farklı olabilir)."""
    class Retention:
        ttls, cleared = [], 0

        async def purge_conversations(self, older_than):
            self.ttls.append(older_than)
            return 2

        async def purge_pending_attachments(self, older_than):
            assert older_than == timedelta(hours=24)
            return 1

        async def clear_expired_raw(self):
            self.cleared += 1
            return 0

    store = Retention()
    assert await ConversationRetention(Directory(), _scope(store), Limits()).run() == 3
    assert store.ttls == [timedelta(days=30)] and store.cleared == 1


async def test_sandbox_objects_expire_by_tenant_limits():
    """ADR-042 / ADR-053: ham ek 24 sa, üretilen dosya 7 gün, çalışma alanı son kullanımdan sonra."""
    store = Store({})
    assert await SandboxObjectSweep(Directory(), store, Limits()).run() == 3
    assert ("attachments", timedelta(hours=24)) in store.sandbox_asked
    assert ("generated", timedelta(days=7)) in store.sandbox_asked
    assert ("workspaces", timedelta(minutes=1440)) in store.sandbox_asked
    assert len(store.sandbox_deleted) == 3


async def test_one_tenants_failure_does_not_stop_the_others():
    class Broken:
        async def tenant_ids(self):
            return [T, uuid.uuid4()]

    class FailingFirst(Limits):
        calls = 0

        async def effective(self, tenant_id):
            self.calls += 1
            if tenant_id == T:
                raise RuntimeError("kısıt okunamadı")
            return await super().effective(tenant_id)

    limits = FailingFirst()
    assert await SandboxObjectSweep(Broken(), Store({}), limits).run() == 3 and limits.calls == 2

"""voice sözleşme sahtesi: `FakeBatchStore` (paket: `tests/contracts/voice/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from hisar_core.errors import AppError
from tests.contracts.voice.fakes.jobs import FakeJobs


class FakeBatchStore:
    """PgBatchStore'un bellek içi karşılığı (durum geçişleri ve sınırlar aynı)."""

    def __init__(self, jobs=None):
        self.batches: dict = {}                  # (tenant, id) → dict
        self.items: dict = {}                    # (tenant, id) → dict
        self.jobs = jobs or FakeJobs()
        self.audit: list = []

    def _view(self, t, b):
        from modules.voice.contract import Batch
        items = [i for (tt, _), i in self.items.items() if tt == t and i["batch_id"] == b["id"]]
        return Batch(b["id"], b["name"], b["channel"], b["status"], b["language"], b["questions"], b["night"],
                     b["created_by"], len(items), sum(i["status"] == "done" for i in items),
                     sum(i["status"] == "failed" for i in items), b["error_code"], b["created_at"],
                     b["started_at"], b["finished_at"], b["not_before"])

    def _file(self, i):
        from modules.voice.contract import BatchItem
        from modules.voice.ports import BatchFile
        item = BatchItem(i["id"], i["filename"], i["size"], i["status"], i["error_code"], i["duration_s"],
                         i["summary"], i["sentiment"], tuple(i["topics"]), tuple(i["answers"]), i["truncated"],
                         i["processed_at"])
        return BatchFile(item, i["content_type"], i["audio_key"], i["transcript_key"])

    def _row(self, t, batch_id):
        b = self.batches.get((t, batch_id))
        if b is None:
            raise AppError("not_found", 404, "yok")
        return b

    async def create(self, tenant_id, draft, channel, actor, open_limit):
        from modules.voice.contract import BATCH_OPEN
        if sum(1 for (t, _), b in self.batches.items() if t == tenant_id and b["status"] in BATCH_OPEN) >= open_limit:
            return None
        b = {"id": uuid4(), "name": draft.name, "channel": channel, "status": "draft", "language": draft.language,
             "questions": draft.questions, "night": draft.night, "created_by": actor, "error_code": None,
             "created_at": datetime.now(UTC), "started_at": None, "finished_at": None, "not_before": None,
             "key_sealed": None}
        self.batches[(tenant_id, b["id"])] = b
        self.audit.append(("voice.batch_created", b["id"]))
        return self._view(tenant_id, b)

    async def add_item(self, tenant_id, batch_id, item_id, filename, content_type, size, audio_key, files_max):
        b = self._row(tenant_id, batch_id)
        if b["status"] != "draft":
            raise AppError("invalid_batch_state", 409, "durum")
        count = sum(1 for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id)
        if count >= files_max:
            return None
        i = {"id": item_id, "batch_id": batch_id, "position": count + 1, "filename": filename,
             "content_type": content_type, "size": size, "audio_key": audio_key, "transcript_key": None,
             "status": "pending", "error_code": None, "duration_s": None, "summary": None, "sentiment": None,
             "topics": (), "answers": (), "truncated": False, "processed_at": None}
        self.items[(tenant_id, item_id)] = i
        return self._file(i).item

    async def start(self, tenant_id, batch_id, key_sealed, status, not_before, job, actor):
        b = self._row(tenant_id, batch_id)
        has = any(t == tenant_id and i["batch_id"] == batch_id for (t, _), i in self.items.items())
        if b["status"] != "draft" or not has:
            raise AppError("invalid_batch_state", 409, "durum")
        b.update(status=status, key_sealed=key_sealed, not_before=not_before)
        await self.jobs.enqueue(job)
        self.audit.append(("voice.batch_started", batch_id))
        return self._view(tenant_id, b)

    async def get(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        return self._view(tenant_id, b) if b else None

    async def files(self, tenant_id, batch_id):
        rows = sorted((i for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id),
                      key=lambda i: i["position"])
        return [self._file(i) for i in rows]

    async def list(self, tenant_id, actor):
        rows = [b for (t, _), b in self.batches.items() if t == tenant_id and actor in (None, b["created_by"])]
        return [self._view(tenant_id, b) for b in sorted(rows, key=lambda b: b["created_at"], reverse=True)]

    async def sealed_key(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        return b["key_sealed"] if b else None

    async def claim(self, tenant_id, batch_id):
        b = self.batches.get((tenant_id, batch_id))
        if b is None or b["status"] not in ("queued", "waiting_window", "running"):
            return False
        b.update(status="running", started_at=b["started_at"] or datetime.now(UTC))
        return True

    async def finish_item(self, tenant_id, item_id, result):
        i = self.items.get((tenant_id, item_id))
        if i is None or i["status"] != "pending":
            return
        i.update(status=result.status, error_code=result.error_code, duration_s=result.duration_s,
                 transcript_key=result.transcript_key or i["transcript_key"], summary=result.summary,
                 sentiment=result.sentiment, topics=result.topics, answers=result.answers,
                 truncated=result.truncated, processed_at=datetime.now(UTC))

    def _cancel_pending(self, tenant_id, batch_id):
        for (t, _), i in self.items.items():
            if t == tenant_id and i["batch_id"] == batch_id and i["status"] == "pending":
                i["status"] = "canceled"

    async def finish(self, tenant_id, batch_id, error_code):
        b = self.batches.get((tenant_id, batch_id))
        if b is None or b["status"] != "running":
            self._cancel_pending(tenant_id, batch_id)
            return "skipped"
        b.update(status="failed" if error_code else "done", error_code=error_code, key_sealed=None,
                 finished_at=datetime.now(UTC))
        self._cancel_pending(tenant_id, batch_id)
        return b["status"]

    async def cancel(self, tenant_id, batch_id, actor):
        from modules.voice.contract import BATCH_OPEN
        b = self._row(tenant_id, batch_id)
        if b["status"] not in BATCH_OPEN:
            raise AppError("invalid_batch_state", 409, "durum")
        b.update(status="canceled", key_sealed=None, finished_at=datetime.now(UTC))
        self._cancel_pending(tenant_id, batch_id)
        self.audit.append(("voice.batch_canceled", batch_id))
        return self._view(tenant_id, b)

    def _keys(self, tenant_id, batch_id):
        return [k for (t, _), i in self.items.items() if t == tenant_id and i["batch_id"] == batch_id
                for k in (i["audio_key"], i["transcript_key"]) if k]

    async def delete(self, tenant_id, batch_id, actor):
        b = self._row(tenant_id, batch_id)
        if b["status"] in ("waiting_window", "queued", "running"):
            raise AppError("invalid_batch_state", 409, "durum")
        keys = self._keys(tenant_id, batch_id)
        await self.purge(tenant_id, batch_id)
        self.audit.append(("voice.batch_deleted", batch_id))
        return keys

    async def expired(self, tenant_id, days):
        from datetime import timedelta
        now = datetime.now(UTC)
        out = []
        for (t, bid), b in self.batches.items():
            if t != tenant_id:
                continue
            old = b["finished_at"] and b["status"] in ("done", "failed", "canceled") \
                and b["finished_at"] < now - timedelta(days=days)
            stale = b["status"] == "draft" and b["created_at"] < now - timedelta(hours=24)
            if old or stale:
                out.append((bid, self._keys(tenant_id, bid)))
        return out

    async def purge(self, tenant_id, batch_id):
        self.batches.pop((tenant_id, batch_id), None)
        for key in [k for k, i in self.items.items() if k[0] == tenant_id and i["batch_id"] == batch_id]:
            self.items.pop(key)

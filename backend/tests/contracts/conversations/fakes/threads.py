"""conversations sözleşme sahtesi: `FakeThreads` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from modules.conversations.contract import THREAD_SORTS, Thread, ThreadDeleted, clean_metadata


class FakeThreads:
    """`Threads`: sahip (anahtar izi) başına thread'ler; zaman her yazımda ilerler (sıralama kararlı olsun)."""

    def __init__(self) -> None:
        self.threads: dict[tuple[UUID, UUID], tuple[str, Thread]] = {}       # (kiracı, kimlik) → (sahip, thread)
        self._clock = datetime(2026, 10, 1, tzinfo=UTC)
        self.events: list[ThreadDeleted] = []                                 # yayımlanan silme olayları

    def _now(self) -> datetime:
        self._clock += timedelta(seconds=1)
        return self._clock

    def _owned(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None:
        found = self.threads.get((tenant_id, thread_id))
        return found[1] if found and found[0] == owner else None

    async def create(self, tenant_id: UUID, owner: str, metadata: dict, thread_id: UUID | None = None) -> Thread:
        meta = clean_metadata(metadata)
        tid = thread_id or uuid4()
        if (tenant_id, tid) in self.threads:
            raise AppError("thread_exists", 409, "Bu kimlikle bir thread var")
        now = self._now()
        thread = Thread(tid, meta, None, 0, now, now)
        self.threads[(tenant_id, tid)] = (owner, thread)
        return thread

    async def get(self, tenant_id: UUID, owner: str, thread_id: UUID) -> Thread | None:
        return self._owned(tenant_id, owner, thread_id)

    def _matching(self, tenant_id, owner, metadata, ids, exclude=()) -> list[Thread]:
        return [t for (tn, _), (o, t) in self.threads.items() if tn == tenant_id and o == owner
                and all(t.metadata.get(k) == v for k, v in (metadata or {}).items())
                and (ids is None or t.id in ids) and t.id not in exclude]

    async def search(self, tenant_id: UUID, owner: str, *, metadata: dict | None = None,
                     ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = (), sort: str = "updated_at",
                     descending: bool = True, limit: int = 10, offset: int = 0) -> list[Thread]:
        if sort not in THREAD_SORTS:
            raise KeyError(sort)
        rows = sorted(self._matching(tenant_id, owner, metadata, ids, exclude), key=lambda t: str(t.id))
        rows.sort(key=lambda t: getattr(t, sort), reverse=descending)
        return rows[offset:offset + limit]

    async def count(self, tenant_id: UUID, owner: str, metadata: dict | None = None, *,
                    ids: tuple[UUID, ...] | None = None, exclude: tuple[UUID, ...] = ()) -> int:
        return len(self._matching(tenant_id, owner, metadata, ids, exclude))

    async def update_metadata(self, tenant_id: UUID, owner: str, thread_id: UUID, metadata: dict) -> Thread | None:
        current = self._owned(tenant_id, owner, thread_id)
        if current is None:
            return None
        updated = replace(current, metadata=clean_metadata(current.metadata | clean_metadata(metadata)),
                          updated_at=self._now())
        self.threads[(tenant_id, thread_id)] = (owner, updated)
        return updated

    async def delete(self, tenant_id: UUID, owner: str, thread_id: UUID) -> bool:
        if self._owned(tenant_id, owner, thread_id) is None:
            return False
        del self.threads[(tenant_id, thread_id)]
        self.events.append(ThreadDeleted(tenant_id, thread_id))
        return True

    async def touch(self, tenant_id: UUID, owner: str, thread_id: UUID) -> None:
        current = self._owned(tenant_id, owner, thread_id)
        if current is not None:
            self.threads[(tenant_id, thread_id)] = (owner, replace(current, updated_at=self._now()))

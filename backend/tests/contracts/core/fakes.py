"""hisar_core portlarının sahteleri (ANAYASA §9): iş kuyruğu (`Jobs`), kısıt deposu (`LimitStore`), kayıtlardaki
grup yolları (`GroupReferences`) ve ortak yardımcılar. Modül sahteleri ve portal testlerinin dünyası kullanır."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.portal_api.fakes import FakeWorld


class FakeJobs:
    """`Jobs` portu (H17): iş, kapsamın (uow) işlemine bağlı — kapsam hatayla çıkarsa iş de geri alınır. Aynı kimlikli
    iş ikinci kez girmez (DBOS'un deterministik iş kimliği)."""

    def __init__(self, world: FakeWorld) -> None:
        self._w = world

    async def enqueue(self, job) -> None:
        if self._w.jobs_fail:
            raise RuntimeError("kuyruk yazılamadı")
        if all(j.job_id != job.job_id for j in self._w.jobs):
            self._w.jobs.append(job)


def queued(world: FakeWorld, workflow: str, *kinds) -> list[tuple]:
    """Kuyruğa giren işlerin argümanları; kimlikler UUID'ye, sayılar int'e döner."""
    def conv(value, kind):
        return UUID(value) if kind is UUID else value
    return [tuple(conv(a, k) for a, k in zip(j.args, kinds, strict=True)) for j in world.jobs if j.workflow == workflow]


def notices(world: FakeWorld) -> list[tuple[str, str, str]]:
    """Kuyruğa giren bildirim işleri: (tür, kayıt, alıcı kullanıcı)."""
    return [tuple(j.args[1:]) for j in world.jobs if j.workflow == "platform.notify"]


async def deliver_notices(world: FakeWorld, notifier, ops_email: str = "", masker=None) -> list[bool]:
    """Bildirim işçisi gibi: kuyruktaki bildirim işlerini sırayla gönderir ve kuyruktan düşer."""
    from modules.platform.services.notification import NotificationService
    service, sent = NotificationService(world, notifier, ops_email, masker), []
    for job in [j for j in world.jobs if j.workflow == "platform.notify"]:
        tenant, kind, ref, user = job.args
        sent.append(await service.send(UUID(tenant), kind, ref, UUID(user) if user else None))
        world.jobs.remove(job)
    return sent


class FakeLimitStore:
    """LimitStore: kuruma özel değerler + gerçek depo gibi `limit.changed` denetim kaydı."""

    def __init__(self, world, tenant_id) -> None:
        self._w, self._t = world, tenant_id

    def _mine(self) -> dict:
        overrides = getattr(self._w, "limit_overrides", None)
        if overrides is None:
            self._w.limit_overrides = overrides = {}
        return overrides.setdefault(self._t, {})

    async def overrides(self, tenant_id):
        return dict(self._mine())

    async def save(self, tenant_id, limit, old, new, actor, reason):
        self._mine()[limit] = new
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason}))

    async def remove(self, tenant_id, limit, old, new, actor, reason):
        self._mine().pop(limit, None)
        self._w.audit.append((self._t, "limit.changed", limit.value, {"old": old, "new": new, "by": actor,
                                                                      "reason": reason, "reset": True}))


def tree(g: str, path: str) -> bool:
    return g == path or g.startswith(f"{path}/")


class FakeGroupRefs:
    """GroupReferences (YT3 K6): kayıtların kullanır listesinde grup yolu ve alt yolları; sayar, temizler."""

    kind = ""

    def __init__(self, world: FakeWorld, tenant_id: UUID) -> None:
        self._w, self._t = world, tenant_id

    async def count(self, path):
        return sum(any(tree(g, path) for g in r.allowed_groups) for r in self._records().values())

    async def sole_use(self, path):
        return sum(bool(r.allowed_groups) and all(tree(g, path) for g in r.allowed_groups)
                   for r in self._records().values())

    async def remove(self, path):
        changed = {k: replace(r, allowed_groups=tuple(g for g in r.allowed_groups if not tree(g, path)))
                   for k, r in self._records().items() if any(tree(g, path) for g in r.allowed_groups)}
        self._store(changed)
        return len(changed)

    async def granted(self, groups):
        from hisar_core.resource_access import GrantedRecord, Grants
        out = []
        for k, r in self._records().items():
            grants = Grants(*(tuple(getattr(r, c, ())) for c in
                              ("allowed_groups", "view_groups", "edit_groups", "delete_groups")))
            if set(groups) & {*grants.allowed, *grants.view, *grants.edit, *grants.delete}:
                out.append(GrantedRecord(self.kind, str(k), getattr(r, "name", str(k)), grants))
        return out


def now():
    return datetime.now(UTC)

"""core sözleşme sahtesi: `FakeJobs` (paket: `tests/contracts/core/fakes/__init__.py`)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from tests.contracts.world import FakeWorld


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


def now():
    return datetime.now(UTC)

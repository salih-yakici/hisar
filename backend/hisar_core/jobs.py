"""İş kuyruklama portu (ANAYASA §3 B5, §8; H17, ADR-056) — yalnızca standart kütüphane.

Üretici taraf (servisler) yalnızca bunu bilir: `Job` tanımını kurar, `Jobs.enqueue` ile verisiyle aynı
transaction'da kuyruğa koyar. Adaptör ve yürütme çerçevesi (DBOS) `hisar_core/durable.py`'de.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID


@dataclass(frozen=True)
class Job:
    app: str                         # işi yürütecek süreç (DBOS uygulama adı, ör. hisar-ingest)
    queue: str
    workflow: str                    # iş akışının kayıtlı adı
    job_id: str                      # deterministik: aynı iş iki kez kuyruğa girmez (ANAYASA §5)
    args: tuple[str | int | UUID, ...] = ()   # kurulduktan sonra UUID metne çevrilmiş (`__post_init__`)
    partition: str | None = None     # bölümlü kuyrukta anahtar (ör. kiracı)
    delay_s: float | None = None

    def __post_init__(self) -> None:
        # DBOS'ta yalnızca kimlik (§2): metin, sayı ya da UUID (metne çevrilir); başka tür kabul edilmez
        if not all(_is_id(a) for a in self.args):     # tiplenmemiş çağıran da olabilir: biçim çalışmada denetlenir
            raise TypeError("iş argümanı yalnızca kimlik olabilir (str, int, UUID)")
        object.__setattr__(self, "args", tuple(str(a) if isinstance(a, UUID) else a for a in self.args))


def _is_id(value: object) -> bool:
    return isinstance(value, str | int | UUID) and not isinstance(value, bool)


class Jobs(Protocol):
    async def enqueue(self, job: Job) -> None:
        """İşi çağıranın açık transaction'ında kuyruğa koyar; commit edilmezse iş de yoktur."""
        ...


class JobResults(Protocol):
    """Kuyruğa girmiş işin sonucunu bekleme (saga'nın eşzamanlı yanıtı, DZ3 A3): iş akışı arka planda sürer,
    çağıran yalnızca bir süre bekler."""

    async def wait(self, job_id: str, timeout_s: float) -> str | None:
        """İşin sonucu (iş akışının döndürdüğü metin); süre dolarsa None (iş sürmeye devam eder)."""
        ...


@dataclass(frozen=True)
class Queue:
    name: str
    worker_concurrency: int | None = None      # bu süreçte aynı anda
    global_concurrency: int | None = None      # bütün kopyalarda aynı anda
    partition_concurrency: int | None = None   # bölüm (ör. kiracı) başına, bütün kopyalarda


@dataclass(frozen=True)
class Schedule:
    """Zamanlanmış iş (cron, UTC): tek adımlı iş akışı. Sonucu yalnızca sayı (işlenen kayıt); iş içerik döndürmez.
    Beklenmeyen hata adımda yakalanıp loglanır: hata metni DBOS'a yazılmaz (§2), sonraki tur yeniden dener."""
    name: str                                  # iş akışının kayıtlı adı, ör. knowledge.sweep_objects
    cron: str
    run: Callable[[], Awaitable[int]]


# --- Modüller arası olaylar (ANAYASA B4, §5 outbox; HS) ----------------------------------------------------------
# Olay, veriyle aynı transaction'da her abone için bir iş olarak kuyruğa girer (DBOS ile transactional outbox).
# İş kimliği olay kimliği + abone: olay iki kez yayımlansa da her abone bir kez çalışır; tüketici yine idempotent
# yazılır (ANAYASA §5, olay tüketicileri olay kimliğiyle tekil).


class Event(Protocol):
    NAME: ClassVar[str]                        # ör. knowledge.collection_deleted

    @property
    def key(self) -> str:
        """Olayın kimliği (aynı olay → aynı anahtar)."""
        ...

    def args(self) -> tuple[str | int, ...]:
        """Tüketicinin aldığı argümanlar: yalnızca kimlik (§2)."""
        ...


@dataclass(frozen=True)
class Subscription:
    event: str                                 # Event.NAME
    app: str                                   # tüketiciyi yürüten süreç (DBOS uygulama adı)
    queue: str
    workflow: str                              # tüketici iş akışının kayıtlı adı


class Events(Protocol):
    async def publish(self, event: Event) -> None:
        """Olayı çağıranın açık transaction'ında, her abone için bir iş olarak kuyruğa koyar."""
        ...


class JobEvents:
    """`Events` → `Jobs`. Aboneler açık listedir (bağlamada verilir); abonesi olmayan olay yayımlanamaz — sessizce
    kaybolmasın."""

    def __init__(self, jobs: Jobs, subscriptions: Sequence[Subscription]) -> None:
        self._jobs, self._subs = jobs, subscriptions

    async def publish(self, event: Event) -> None:
        targets = [s for s in self._subs if s.event == event.NAME]
        if not targets:
            raise LookupError(f"olayın abonesi yok: {event.NAME}")
        for s in targets:
            await self._jobs.enqueue(Job(s.app, s.queue, s.workflow, f"evt:{event.NAME}:{event.key}:{s.workflow}",
                                         event.args()))

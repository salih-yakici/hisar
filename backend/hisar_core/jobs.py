"""İş kuyruklama portu (ANAYASA §3 B5, §8; H17, ADR-056) — yalnızca standart kütüphane.

Üretici taraf (servisler) yalnızca bunu bilir: `Job` tanımını kurar, `Jobs.enqueue` ile verisiyle aynı
transaction'da kuyruğa koyar. Adaptör ve yürütme çerçevesi (DBOS) `hisar_core/durable.py`'de.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class Job:
    app: str                         # işi yürütecek süreç (DBOS uygulama adı, ör. hisar-ingest)
    queue: str
    workflow: str                    # iş akışının kayıtlı adı
    job_id: str                      # deterministik: aynı iş iki kez kuyruğa girmez (ANAYASA §5)
    args: tuple[str | int, ...] = ()
    partition: str | None = None     # bölümlü kuyrukta anahtar (ör. kiracı)
    delay_s: float | None = None

    def __post_init__(self) -> None:
        # DBOS'ta yalnızca kimlik (§2): metin, sayı ya da UUID (metne çevrilir); başka tür kabul edilmez
        args = tuple(str(a) if isinstance(a, UUID) else a for a in self.args)
        if any(isinstance(a, bool) or not isinstance(a, str | int) for a in args):
            raise TypeError("iş argümanı yalnızca kimlik olabilir (str, int, UUID)")
        object.__setattr__(self, "args", args)


class Jobs(Protocol):
    async def enqueue(self, job: Job) -> None:
        """İşi çağıranın açık transaction'ında kuyruğa koyar; commit edilmezse iş de yoktur."""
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

"""İş kuyruklama ve dayanıklı iş akışı altyapısı (ANAYASA §2 altyapı tabloları, §3 B5, §8; H17, ADR-056).

Çerçeve DBOS Transact; tabloları `hisar` veritabanında, `dbos` şemasında (`scripts/dbos_migrate.py`).

- **Üretici taraf** `Jobs` portunu kullanır ve DBOS'u bilmez. İş, verisiyle aynı transaction'da kuyruğa girer;
  transaction geri alınırsa iş de yoktur (`DbosJobs`, `DBOSClient.enqueue_in_transaction`).
- **Yürütücü taraf** (modülün `workflows/` katmanı) DBOS'u doğrudan kullanır. Veritabanı işi
  `datasource.transaction` ile yapılır: kiracı bağlamında, `READ COMMITTED`, adım sonucu veriyle aynı transaction'da
  kaydedilir.
- DBOS'ta yalnızca kimlik saklanır (§2): iş argümanları kimlik türleriyle sınırlı, serileştirme düz JSON.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
from typing import Any, Protocol, TypeVar
from uuid import UUID

from dbos import DBOS, AsyncSQLAlchemyDatasource, DBOSClient, DBOSConfig, DBOSPortableJSONSerializer, EnqueueOptions
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session

from hisar_core.config import get_settings

SCHEMA = "dbos"
APP_ROLE = "hisar_app"
SERIALIZER = DBOSPortableJSONSerializer()

_SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")
_tenant: ContextVar[UUID | None] = ContextVar("hisar_job_tenant", default=None)

R = TypeVar("R")


# --- Üretici taraf: port ve DBOS adaptörü ------------------------------------------------------------------------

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


class DbosJobs:
    """`Jobs` → DBOS. Oturuma bağlıdır (depolar gibi); aynı kimlikli iş zaten varsa mevcut kayıt kalır."""

    def __init__(self, session: AsyncSession, client: DBOSClient) -> None:
        self._session, self._client = session, client

    async def enqueue(self, job: Job) -> None:
        options: EnqueueOptions = {"workflow_name": job.workflow, "queue_name": job.queue,
                                   "workflow_id": job.job_id, "application_name": job.app}
        if job.partition is not None:
            options["queue_partition_key"] = job.partition
        if job.delay_s:
            options["delay_seconds"] = job.delay_s
        conn = await self._session.connection()
        await conn.run_sync(lambda sync_conn: self._client.enqueue_in_transaction(sync_conn, options, *job.args))


def make_client(database_url: str | None = None) -> DBOSClient:
    """Üretici süreçlerin istemcisi. Kuyruğa koyma çağıranın bağlantısından yapılır; kendi havuzu küçük ve tembel."""
    return DBOSClient(system_database_url=database_url or _database_url(), dbos_system_schema=SCHEMA,
                      serializer=SERIALIZER, system_database_pool_size=1, lazy=True)


# --- Yürütücü taraf: kiracı bağlamlı transaction ve süreç açılışı ------------------------------------------------

class _TenantSession(Session):
    """DBOS transaction oturumu: kiracı bağlamı her transaction başında kurulur (ANAYASA §7.1)."""


@event.listens_for(_TenantSession, "after_begin")
def _set_tenant(session: Session, transaction: Any, connection: Any) -> None:
    tenant = _tenant.get()
    if tenant is None:
        raise RuntimeError("kiracı bağlamı yok: DBOS transaction'ı tenant_id ile çağrılır")
    connection.execute(_SET_TENANT, {"t": str(tenant)})


class TenantDatasource:
    """DBOS async datasource'u; transaction fonksiyonları içe aktarımda tanımlanır, datasource açılışta kurulur.

    `@datasource.transaction` ile süslenen fonksiyonun ilk argümanı `tenant_id`'dir; bağlam ondan kurulur, boşsa
    transaction açılmaz. Fonksiyon içinde oturum `datasource.session()`.
    """

    def __init__(self) -> None:
        self._ds: AsyncSQLAlchemyDatasource | None = None

    async def open(self, engine: AsyncEngine) -> None:
        self._ds = await AsyncSQLAlchemyDatasource.create(
            engine.url.render_as_string(hide_password=True), engine=engine, schema=SCHEMA, serializer=SERIALIZER,
            sessionmaker=async_sessionmaker(sync_session_class=_TenantSession, expire_on_commit=False),
            run_migrations=False)  # göç `make migrate`'te; burada yalnızca şemanın güncel olduğu doğrulanır

    def transaction(self, fn: Callable[..., Coroutine[Any, Any, R]]) -> Callable[..., Coroutine[Any, Any, R]]:
        @wraps(fn)
        async def run(tenant_id: UUID | str, *args: Any, **kwargs: Any) -> R:
            token = _tenant.set(UUID(str(tenant_id)))
            try:
                return await self._opened().run_tx_step_async(
                    {"isolation_level": "READ COMMITTED"}, fn, tenant_id, *args, **kwargs)
            finally:
                _tenant.reset(token)
        return run

    def session(self) -> AsyncSession:
        return self._opened().sql_session()

    def _opened(self) -> AsyncSQLAlchemyDatasource:
        if self._ds is None:
            raise RuntimeError("DBOS datasource açılmadı (jobs.launch)")
        return self._ds


datasource = TenantDatasource()


@dataclass(frozen=True)
class Queue:
    name: str
    worker_concurrency: int | None = None      # bu süreçte aynı anda
    global_concurrency: int | None = None      # bütün kopyalarda aynı anda
    partition_concurrency: int | None = None   # bölüm (ör. kiracı) başına, bütün kopyalarda


class _WorkflowIdFilter(logging.Filter):
    """İş akışı içinde yazılan log satırına iş kimliği (`job_id`, ANAYASA §4.3)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if (workflow_id := DBOS.workflow_id) is not None:
            record.job_id = workflow_id
        return True


_workflow_id_filter = _WorkflowIdFilter()


async def launch(app: str, engine: AsyncEngine, queues: Sequence[Queue] = ()) -> None:
    """Süreçte DBOS'u başlatır. Uygulamanın olay döngüsünden çağrılır: async iş akışları o döngüde koşar.

    Sistem tabloları uygulama verisiyle aynı veritabanında; adres verilen engine'den alınır (`hisar_app`).

    Executor kimliği ortamdan (`DBOS__VMID`, kopya başına benzersiz ve kalıcı, ANAYASA §8). Dışarı bağlantı yok:
    Conductor anahtarı verilmez, OTLP kapalı (§7.11). Uygulama sürümü verilmez; iş akışı değişiklikleri
    `DBOS.patch_async` ile (enable_patching).
    """
    config: DBOSConfig = {
        "name": app,
        "system_database_url": engine.url.render_as_string(hide_password=False),
        "dbos_system_schema": SCHEMA,
        "sys_db_pool_size": get_settings().dbos_sys_db_pool_size,
        "serializer": SERIALIZER,
        "run_migrations": False,
        "enable_patching": True,
        "enable_otlp": False,
    }
    for handler in logging.getLogger().handlers:
        handler.addFilter(_workflow_id_filter)
    await datasource.open(engine)          # DBOS datasource'ların launch'tan önce kurulmasını ister
    DBOS(config=config)
    if queues:
        DBOS.listen_queues([q.name for q in queues])   # DBOS'un iç kuyruğu (zamanlanmış işler) her zaman dinlenir
    DBOS.launch()
    for q in queues:
        await DBOS.register_queue_async(q.name, worker_concurrency=q.worker_concurrency,
                                        global_concurrency=q.global_concurrency,
                                        partition_concurrency=q.partition_concurrency)


async def shutdown() -> None:
    DBOS.destroy()
    # DBOS, döngünün varsayılan havuzunu (asyncio.to_thread) kendi havuzuyla değiştirir ve destroy'da kapatır;
    # döngü açık kalırsa (kapanıştaki diğer temizlikler, testler) to_thread çalışmaya devam etsin
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor())
    for handler in logging.getLogger().handlers:
        handler.removeFilter(_workflow_id_filter)


def _database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL tanımlı değil (infra/.env)")
    return url

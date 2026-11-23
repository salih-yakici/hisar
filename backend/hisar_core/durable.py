"""Dayanıklı iş akışı altyapısı: `Jobs` portunun DBOS adaptörü ve süreç çalışma zamanı (ANAYASA §2 altyapı
tabloları, §3 B5, §8; H17, ADR-056). Port `hisar_core/jobs.py`'de.

Çerçeve DBOS Transact; tabloları `hisar` veritabanında, `dbos` şemasında (`scripts/dbos_migrate.py`).

- **Üretici taraf** `Jobs` portunu kullanır ve DBOS'u bilmez. İş, verisiyle aynı transaction'da kuyruğa girer;
  transaction geri alınırsa iş de yoktur (`DbosJobs`, `DBOSClient.enqueue_in_transaction`). İş akışı adı sahibin
  sözleşmesindeki `WORKFLOW_CLASSES` eşlemesiyle DBOS sınıfına ve örneğine çözülür (ADR-096).
- **Yürütücü taraf** (modülün `workflows/` katmanı) DBOS'u doğrudan kullanır: iş akışları `DBOSConfiguredInstance`
  sınıflarında (`@DBOS.dbos_class(class_name=...)`, `config_name = INSTANCE_NAME`); örnek bağımlılığını kurucuda alır
  ve bağlamada `launch`'tan önce kurulur. Veritabanı işi
  `datasource.transaction` ile yapılır: kiracı bağlamında, `READ COMMITTED`, adım sonucu veriyle aynı transaction'da
  kaydedilir.
- DBOS'ta yalnızca kimlik saklanır (§2): iş argümanları kimlik türleriyle sınırlı, serileştirme düz JSON.
"""
from __future__ import annotations

import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from functools import wraps
from typing import TYPE_CHECKING, Any, Literal, TypedDict, TypeVar
from uuid import UUID

from dbos import (
    DBOS,
    AsyncSQLAlchemyDatasource,
    DBOSClient,
    DBOSConfig,
    DBOSConfiguredInstance,
    DBOSPortableJSONSerializer,
    EnqueueOptions,
    WorkflowHandleAsync,
)
from sqlalchemy import Connection, event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import Session

from hisar_core import metrics
from hisar_core.config import get_settings
from hisar_core.db import make_sync_engine
from hisar_core.jobs import Job, Queue, Schedule

if TYPE_CHECKING:
    from prometheus_client.core import GaugeMetricFamily

SCHEMA = "dbos"
APP_ROLE = "hisar_app"
SERIALIZER = DBOSPortableJSONSerializer()
RESULT_POLLING_S = 0.5               # iş sonucunu bekleyen istek kaydı bu aralıkla yoklar (DbosJobResults)
QUEUE_SCAN_MAX = 10_000              # kuyruk okumasında en çok iş (derinlik ve sıra bilgisi bu değerde kesilir)
RECOVERY_MAX = 3                     # çöküşten sonra iş akışı en çok bu kadar kurtarılır (max_recovery_attempts)
INSTANCE_NAME = "default"            # iş akışı sınıfının süreçteki tek örneği (DBOS config_name; ADR-096)


class StepRetry(TypedDict):
    """`@DBOS.step(**RETRY_…)` yeniden deneme politikası (dayanıklılık sabiti, DZ4 adım 6): bekleme
    `interval_seconds × backoff_rate^(deneme-1)`."""
    retries_allowed: Literal[True]
    max_attempts: int
    interval_seconds: float
    backoff_rate: float


RETRY_OUTBOX: StepRetry = {"retries_allowed": True, "max_attempts": 6, "interval_seconds": 10, "backoff_rate": 2}
"""Olay kutusu tüketicisi ve ekip eşitleme (connections): geçici hata ~5 dakikaya yayılır."""
RETRY_SMTP: StepRetry = {"retries_allowed": True, "max_attempts": 6, "interval_seconds": 30, "backoff_rate": 2}
"""E-posta bildirimi (platform): SMTP kesintisi ~15 dakikaya yayılır."""
RETRY_GPU: StepRetry = {"retries_allowed": True, "max_attempts": 4, "interval_seconds": 30, "backoff_rate": 2}
"""GPU'lu ses işi (voice toplu iş ve görüşme kaydı)."""
RETRY_EMBEDDING: StepRetry = {"retries_allowed": True, "max_attempts": 5, "interval_seconds": 15, "backoff_rate": 2}
"""Gömme kesintisi (knowledge alma hattı)."""
RETRY_PROVISION: StepRetry = {"retries_allowed": True, "max_attempts": 5, "interval_seconds": 3, "backoff_rate": 2}
"""Kısa ömürlü dış kurulum çağrısı (connections bağlantı kurulumu)."""
RETRY_TASK: StepRetry = {"retries_allowed": True, "max_attempts": 5, "interval_seconds": 5, "backoff_rate": 2}
"""Zamanlanmış görev koşusunun başlatılması (harness)."""

log = logging.getLogger("hisar.jobs")
_SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")
_tenant: ContextVar[UUID | None] = ContextVar("hisar_job_tenant", default=None)

R = TypeVar("R")


# --- Üretici taraf: port ve DBOS adaptörü ------------------------------------------------------------------------

class JobsClient(DBOSClient):
    """Üretici istemci: DBOS istemcisi + iş akışı adı → DBOS sınıf adı eşlemesi (sahiplerin `WORKFLOW_CLASSES`'ı,
    süreç bağlamada verir). Kuyruktaki satır sınıf ve örnek adını taşır; DBOS kurtarma ve kuyruktan almada örneği
    yalnızca bununla bulur (ADR-096)."""

    def __init__(self, workflow_classes: Mapping[str, str], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.workflow_classes: Mapping[str, str] = dict(workflow_classes)


class DbosJobs:
    """`Jobs` → DBOS. Oturuma bağlıdır (depolar gibi); aynı kimlikli iş zaten varsa mevcut kayıt kalır."""

    def __init__(self, session: AsyncSession, client: JobsClient) -> None:
        self._session, self._client = session, client

    async def enqueue(self, job: Job) -> None:
        class_name = self._client.workflow_classes.get(job.workflow)
        if class_name is None:          # iş yanlış biçimde (sınıfsız) kuyruğa girip kurtarılamaz kalmasın
            raise LookupError(f"iş akışının sınıfı bu sürecin eşlemesinde yok: {job.workflow}")
        options: EnqueueOptions = {"workflow_name": job.workflow, "queue_name": job.queue,
                                   "workflow_id": job.job_id, "application_name": job.app,
                                   "class_name": class_name, "instance_name": INSTANCE_NAME}
        if job.partition is not None:
            options["queue_partition_key"] = job.partition
        if job.delay_s:
            options["delay_seconds"] = job.delay_s
        conn = await self._session.connection()

        def enqueue(sync_conn: Connection) -> None:
            self._client.enqueue_in_transaction(sync_conn, options, *job.args)
        await conn.run_sync(enqueue)


class DbosJobResults:
    """`JobResults` → DBOS: iş akışının kaydını yoklar (DBOS istemcisinin kendi bekleme yolu)."""

    def __init__(self, client: DBOSClient, polling_s: float = RESULT_POLLING_S) -> None:
        self._client, self._polling_s = client, polling_s

    async def wait(self, job_id: str, timeout_s: float) -> str | None:
        handle: WorkflowHandleAsync[object] = await self._client.retrieve_workflow_async(job_id)
        try:
            result = await asyncio.wait_for(handle.get_result(polling_interval_sec=self._polling_s), timeout_s)
        except TimeoutError:
            return None
        return str(result)


def make_client(database_url: str | None = None, *, instances: Mapping[str, str] | None = None) -> JobsClient:
    """Üretici süreçlerin istemcisi. Kuyruğa koyma çağıranın bağlantısından yapılır; kendi havuzu küçük ve tembel.
    `instances`: sürecin kuyruğa koyduğu iş akışları → DBOS sınıf adı (sahiplerin `WORKFLOW_CLASSES`'ı); yalnızca
    okuyan istemcide (saklama, boşaltma, gösterge) boş."""
    url = database_url or _database_url()
    return JobsClient(instances or {}, system_database_url=url,
                      system_database_engine=make_sync_engine(url, pool_size=1), dbos_system_schema=SCHEMA,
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
        """Süreç başına bir kez: DBOS datasource'u yalnızca ilk açılıştan önce kaydeder (yeniden açılışta aynısı)."""
        if self._ds is not None:
            if self._ds.engine is not engine:
                raise RuntimeError("DBOS datasource başka bir engine ile açılmış")
            return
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


def _register(schedule: Schedule) -> Callable[[datetime, Any], Coroutine[Any, Any, None]]:
    run = schedule.run

    @DBOS.step(name=f"{schedule.name}.run")
    async def step() -> int:
        try:
            return await run()
        except Exception:
            log.exception("job.failed", extra={"job": schedule.name})
            return -1

    @DBOS.workflow(name=schedule.name)
    async def workflow(scheduled_at: datetime, context: Any) -> None:
        await step()

    return workflow


class _WorkflowIdFilter(logging.Filter):
    """İş akışı içinde yazılan log satırına iş kimliği (`job_id`, ANAYASA §4.3)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if (workflow_id := DBOS.workflow_id) is not None:
            record.job_id = workflow_id
        return True


_workflow_id_filter = _WorkflowIdFilter()


async def launch(app: str, engine: AsyncEngine, queues: Sequence[Queue] = (), schedules: Sequence[Schedule] = (),
                 instances: Sequence[DBOSConfiguredInstance] = ()) -> None:
    """Süreçte DBOS'u başlatır. Uygulamanın olay döngüsünden çağrılır: async iş akışları o döngüde koşar.

    `instances`: sürecin yürüttüğü iş akışı sınıflarının örnekleri, bağlamada bu çağrıdan önce kurulmuş (örnek
    kurucusunda DBOS'a kaydolur; DBOS örneklerin açılıştan önce kurulmasını ister). Örnek adı `INSTANCE_NAME`.

    Sistem tabloları uygulama verisiyle aynı veritabanında; adres verilen engine'den alınır (`hisar_app`).

    Executor kimliği ortamdan (`DBOS__VMID`, kopya başına benzersiz ve kalıcı, ANAYASA §8). Dışarı bağlantı yok:
    Conductor anahtarı verilmez, OTLP kapalı (§7.11). Uygulama sürümü sabit ve uygulamaya özgü (uygulama adı):
    dağıtımlar arasında değişmez, yarım kalan iş yeni sürümde kurtarılır; iş akışı değişiklikleri `DBOS.patch_async`
    ile (enable_patching). Sürüm adı verilmezse patching hepsine aynı adı (`PATCHING_ENABLED`) verir ve aynı sistem
    veritabanını paylaşan ikinci uygulama açılmaz.
    """
    config: DBOSConfig = {
        "name": app,
        "system_database_url": engine.url.render_as_string(hide_password=False),
        "dbos_system_schema": SCHEMA,
        "sys_db_pool_size": get_settings().dbos_sys_db_pool_size,
        "serializer": SERIALIZER,
        "run_migrations": False,
        "enable_patching": True,
        "application_version": app,
        "enable_otlp": False,
    }
    # Süreç kullanıcısının kasadaki parolası (SG F1.6, SR): DBOS'un sistem motoru da aynı kimlik kaynağından
    system_engine = make_sync_engine(engine.url.render_as_string(hide_password=False),
                                     pool_size=get_settings().dbos_sys_db_pool_size)
    if system_engine is not None:
        config["system_database_engine"] = system_engine
    for handler in logging.getLogger().handlers:
        handler.addFilter(_workflow_id_filter)
    if stray := [type(i).__name__ for i in instances if i.config_name != INSTANCE_NAME]:
        raise RuntimeError(f"iş akışı örneğinin adı {INSTANCE_NAME!r} olmalı: {stray}")
    await datasource.open(engine)          # DBOS datasource'ların launch'tan önce kurulmasını ister
    DBOS(config=config)
    try:
        await _start(queues, schedules)
    except BaseException:
        DBOS.destroy()                       # yarım açılış süreçte asılı kalmasın
        raise


async def _start(queues: Sequence[Queue], schedules: Sequence[Schedule]) -> None:
    workflows = [(s, _register(s)) for s in schedules]       # kayıt launch'tan önce (kurtarma adla bulur)
    if queues:
        DBOS.listen_queues([q.name for q in queues])   # DBOS'un iç kuyruğu (zamanlanmış işler) her zaman dinlenir
    DBOS.launch()
    for q in queues:
        await DBOS.register_queue_async(q.name, worker_concurrency=q.worker_concurrency,
                                        global_concurrency=q.global_concurrency,
                                        partition_concurrency=q.partition_concurrency)
    # Bu uygulamanın zamanlamaları açılışta yeniden yazılır (kod tek kaynak); kaçırılan turlar telafi edilmez
    await DBOS.apply_schedules_async([{"schedule_name": s.name, "workflow_fn": wf, "schedule": s.cron}
                                      for s, wf in workflows])


async def shutdown() -> None:
    DBOS.destroy()
    # DBOS, döngünün varsayılan havuzunu (asyncio.to_thread) kendi havuzuyla değiştirir ve destroy'da kapatır;
    # döngü açık kalırsa (kapanıştaki diğer temizlikler, testler) to_thread çalışmaya devam etsin
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor())
    for handler in logging.getLogger().handlers:
        handler.removeFilter(_workflow_id_filter)



async def run_worker(app: str, engine: AsyncEngine, queues: Sequence[Queue] = (), schedules: Sequence[Schedule] = (),
                     *, metrics_port: int | None, instances: Sequence[DBOSConfiguredInstance] = (),
                     cleanup: Callable[[], Awaitable[None]] | None = None) -> None:
    """İşçi sürecinin ana döngüsü (DZ4 §F; ingest, koşu, webhook, ses işçileri): SIGTERM / SIGINT'e kadar DBOS açık,
    `/metrics` iç portta. Kapanışta DBOS durur, sonra çağıranın kaynakları (`cleanup`) ve motor kapanır."""
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    with metrics.serve(metrics_port):
        await launch(app, engine, queues, schedules, instances)
        try:
            await stop.wait()
        finally:
            await shutdown()
            if cleanup is not None:
                await cleanup()
            await engine.dispose()

_TERMINAL = ["SUCCESS", "ERROR", "CANCELLED", "MAX_RECOVERY_ATTEMPTS_EXCEEDED"]
_RETENTION_BATCH = 500


class DbosRetention:
    """Biten DBOS iş kayıtlarının saklaması (`dbos_retention_days`). DBOS'un kendi temizliği yalnızca Conductor'dan
    tetiklenir; Conductor kullanılmadığı için (§7.11) public istemci API'siyle silinir. Süren işlere dokunulmaz."""

    def __init__(self, client: DBOSClient, days: int) -> None:
        self._client, self._days = client, days

    async def run(self) -> int:
        cutoff = (datetime.now(UTC) - timedelta(days=self._days)).isoformat()
        deleted = 0
        while batch := await self._client.list_workflows_async(
                status=_TERMINAL, completed_before=cutoff, limit=_RETENTION_BATCH, load_input=False,
                load_output=False):
            await self._client.delete_workflows_async([w.workflow_id for w in batch], delete_children=True)
            deleted += len(batch)
        if deleted:
            log.info("jobs.retention", extra={"workflows": deleted})
        return deleted


_FAILED_WINDOW_S = 3600


class JobsCollector:
    """Prometheus göstergeleri (H17): kuyruk derinliği, bekleyen işlerin yaşı (p95), son bir saatte başarısız biten
    işler. Kazıma anında DBOS'un public istemcisiyle okunur (ayrı iş ya da tablo yok). Etiketler kuyruk ve iş akışı
    adı: düşük kardinalite, kiracı yok."""

    def __init__(self, client: DBOSClient, queues: Sequence[str]) -> None:
        self._client, self._queues = client, list(queues)

    def collect(self) -> Iterator[GaugeMetricFamily]:  # prometheus_client Collector arayüzü (kazıma iş parçacığında)
        from prometheus_client.core import GaugeMetricFamily

        queued = GaugeMetricFamily("hisar_jobs_queued", "Kuyrukta bekleyen iş", labels=["queue"])
        wait = GaugeMetricFamily("hisar_jobs_wait_p95_seconds", "Bekleyen işlerin yaşı (p95)", labels=["queue"])
        failed = GaugeMetricFamily("hisar_jobs_failed_recent", "Son bir saatte başarısız biten iş",
                                   labels=["workflow"])
        now_ms = datetime.now(UTC).timestamp() * 1000
        try:
            for name in self._queues:
                rows = self._client.list_queued_workflows(queue_name=name, status="ENQUEUED", limit=QUEUE_SCAN_MAX,
                                                          load_input=False, load_output=False)
                ages = sorted((now_ms - (w.created_at or now_ms)) / 1000 for w in rows)
                queued.add_metric([name], len(rows))
                wait.add_metric([name], ages[int(0.95 * (len(ages) - 1))] if ages else 0.0)
            since = datetime.fromtimestamp(now_ms / 1000 - _FAILED_WINDOW_S, UTC).isoformat()
            counts: dict[str, int] = {}
            for w in self._client.list_workflows(status=["ERROR", "MAX_RECOVERY_ATTEMPTS_EXCEEDED"],
                                                 completed_after=since, limit=QUEUE_SCAN_MAX, load_input=False,
                                                 load_output=False):
                counts[w.name] = counts.get(w.name, 0) + 1
            for name, n in counts.items():
                failed.add_metric([name], n)
        except Exception:
            log.warning("jobs.metrics_failed", exc_info=True)
        yield from (queued, wait, failed)


def _database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL tanımlı değil (infra/.env)")
    return url

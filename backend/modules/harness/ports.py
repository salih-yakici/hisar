"""harness modülünün dış bağımlılıkları (ANAYASA §4; M7: süreçten modüle): model geçidi, eşzamanlılık kapısı, arama,
bekleyen işlemler, MCP araçları, koşu kaydı ve deposu, dosya deposu, webhook; portalın kiracı işlemi birimi.
Servisler yalnızca bunları bilir."""
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from hisar_core.jobs import Job, Jobs, Subscription
from hisar_core.limits import Limit
from modules.connections.contract import CatalogTool, McpServer, ToolCatalog  # noqa: F401 — sözleşmeler (HS 4a)
from modules.harness.contract import GeneratedFiles, WebhookSettings
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.run import Claimed, Run
from modules.harness.domain.run_record import RunRecord
from modules.harness.domain.tasks import AgentTask, TaskApproval, TaskDraft, TaskRun
from modules.knowledge.contract import DocumentInfo, DocumentText, Library  # noqa: F401
from modules.platform.contract import (  # noqa: F401 — port sözleşmesi platformun (HS)
    AuditLog,
    Members,
    TenantAccount,
    TenantGuard,
    TenantLimits,
)
from modules.sandbox.contract import SandboxPolicy  # noqa: F401
from modules.studio.contract import AssistantCatalog, AssistantLookup, StoredAssistant  # noqa: F401


class ModelGateway(Protocol):
    """Model çağrısı. Her metot CallerKey ister: servis anahtarıyla çağrı yapmanın yolu yok."""

    async def complete(self, caller: CallerKey, body: dict) -> dict: ...

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        """Hata durumu akış BAŞLAMADAN yükselir."""
        ...

    async def stream_chat(self, caller: CallerKey, body: dict) -> AsyncIterator[dict]:
        """Ayrıştırılmış akış parçaları (chat.completion.chunk); akış ortası hata AppError."""
        ...

    async def embed(self, caller: CallerKey, model: str, text: str) -> list[float]:
        """Tek metnin gömmesi (araç seçimi, ADR-048), müşterinin anahtarıyla. Ulaşılamazsa AppError."""
        ...


class Gate(Protocol):
    """Kiracı başına eşzamanlı ajan kapısı (agent_concurrency). Süreç içi ya da Redis (çok kopya, ADR-048)."""

    async def try_enter(self, tenant_id: UUID, limit: int) -> bool: ...

    async def leave(self, tenant_id: UUID) -> None: ...


class Calculator(Protocol):
    """calculate aracı (docs/07): ifadeyi değerlendirir; hatada `domain.calculator.CalculationError`."""

    def calculate(self, expression: str) -> str: ...




@dataclass(frozen=True)
class SearchHit:
    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None






class DocumentSearch(Protocol):
    """rag-service. Sorgu gömmesi çağıranın anahtarıyla (ADR-009)."""

    async def search(self, caller: CallerKey, collection_ids: tuple[UUID, ...], query: str,
                     top_k: int) -> list[SearchHit]: ...








@dataclass(frozen=True)
class PendingAction:
    """Onay bekleyen yazma işlemi (ADR-040). `arguments` yalnızca karar anına kadar saklanır."""
    id: UUID
    connection_slug: str
    tool: str
    arguments: dict
    expires_at: datetime
    thread_id: str | None = None          # sürdürülecek çalıştırma (ADR-044)


class PendingActions(Protocol):
    """Onaylı yazma (ADR-040): öneri ve karar. Karar atomik — bir işlem en çok bir kez çalışır."""

    async def propose(self, tenant_id: UUID, user: str, assistant_slug: str, connection_slug: str, tool: str,
                      arguments: dict, ttl_s: int, *, thread_id: str | None = None,
                      tool_call_id: str | None = None) -> PendingAction: ...

    async def find(self, tenant_id: UUID, thread_id: str, tool_call_id: str) -> PendingAction | None:
        """Aynı çalıştırmanın aynı araç çağrısı için yazılmış işlem (devamda öneri ikinci kez yazılmaz)."""
        ...

    async def decide(self, tenant_id: UUID, action_id: UUID, user: str, assistant_slug: str,
                     approve: bool, again: bool = False) -> PendingAction:
        """Bekleyen ve süresi geçmemiş, aynı kullanıcı + asistanın işlemi. Argümanlar silinir, dönen nesnede
        kalır. Yoksa AppError(mcp_action_not_found 404 / mcp_action_expired 410 / mcp_action_decided 409).
        `again`: düşen arka plan koşusu kurtarılıyor — aynı karar zaten yazılmışsa yeniden yazılmaz, işlem döner."""
        ...

    async def failed(self, tenant_id: UUID, action_id: UUID) -> None: ...

    async def record_auto(self, tenant_id: UUID, approver: str, assistant_slug: str, connection_slug: str,
                          tool: str) -> None:
        """API `auto` kipinde onaysız çalışan yazma: işlem kaydı (onaylandı) + denetim; argüman yazılmaz."""
        ...






class McpTools(Protocol):
    """LiteLLM MCP geçidi, MÜŞTERİNİN anahtarıyla (ADR-009/021): takım izni yalnızca kurumun açtığı araçları
    çağırtır. Araç listesi canlı alınmaz, katalogdan (ADR-048). Araç girdisi ve çıktısı loglanmaz (ANAYASA §7.7)."""

    async def call(self, caller: CallerKey, name: str, arguments: dict, per_user: bool = False) -> tuple[str, bool]:
        """(metin, hata mı). Ulaşılamazsa AppError(mcp_unreachable). `per_user` (ADR-072): çağrı kullanıcının kendi
        belirteciyle; bağlı değilse AppError(mcp_user_auth_required)."""
        ...




class RunLog(Protocol):
    """Asistan koşu özeti (ADR-031): içeriksiz; yazılamazsa cevap etkilenmez."""

    async def record(self, tenant_id: UUID, run: RunRecord) -> None: ...


# --- Sandbox (ADR-042): sözleşme sandbox modülünde (M1 adım 3) ------------------------------------------------
from modules.sandbox.contract import ExecOutcome  # noqa: E402, F401
from modules.sandbox.contract import Sandboxes as Sandbox  # noqa: E402, F401


@dataclass(frozen=True)
class GeneratedFile:
    id: UUID
    name: str
    size: int
    content_type: str


class FileStore(Protocol):
    """Sandbox dosyaları (göç 0038): ham ek okunur (yalnızca kiracının öneki), üretilen dosya yazılır + kaydedilir."""

    async def read_attachment(self, tenant_id: UUID, key: str) -> bytes | None: ...

    async def save_generated(self, tenant_id: UUID, user: str, assistant_slug: str, name: str, data: bytes,
                             content_type: str, ttl_days: int, run_id: UUID | None = None) -> GeneratedFile: ...

    async def read_generated(self, key: str) -> bytes | None: ...


# --- Çalıştırma API'si (ADR-046) -----------------------------------------------------------------------------------
class RunStore(Protocol):
    """Çalıştırma API'si koşuları (göç 0055 `runs`): kiracı süzgeçli; yalnızca başlatan anahtarın izi (key_ref)
    ile okunur."""

    async def create(self, tenant_id: UUID, key_ref: str, key_alias: str | None, model: str, status: str,
                     input: dict) -> Run: ...

    async def get(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> Run | None: ...

    async def get_task_run(self, tenant_id: UUID, run_id: UUID, task_id: UUID) -> Run | None:
        """Görev koşusu (OT O2): anahtarla değil görevle — sahibinin yeni görev anahtarı onay verebilsin."""
        ...

    async def update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict | None = None,
                     required_action: dict | None = None, error_code: str | None = None) -> Run: ...

    async def file(self, tenant_id: UUID, run_id: UUID, file_id: UUID) -> tuple[str, str, str] | None:
        """(ad, tür, nesne anahtarı) — dosya bu çalıştırmanınsa."""
        ...

    async def enqueue(self, tenant_id: UUID, run_id: UUID, key_ref: str, key_alias: str | None, model: str,
                      input: dict, key_sealed: str, files: dict[str, str], *, limit: int,
                      thread_id: UUID | None = None, command: dict | None = None, channel: str = "api",
                      task_id: UUID | None = None) -> Run | None:
        """Arka plan koşusu (pending) ve DBOS işi aynı transaction'da (`run_job`, bölüm = thread). Kiracının
        kuyruktaki + süren arka plan koşusu `limit`'e ulaştıysa None. `task_id`: otonom görevin koşusu (OT O1)."""
        ...

    async def start_thread_run(self, tenant_id: UUID, run_id: UUID, thread_id: UUID, key_ref: str,
                               key_alias: str | None, model: str, input: dict) -> Run | None:
        """İstek sürecindeki thread koşusu: thread'de kuyrukta ya da süren koşu yoksa running açılır; varsa None."""
        ...

    async def thread_runs(self, tenant_id: UUID, thread_id: UUID, key_ref: str, limit: int, offset: int,
                          status: str | None = None) -> list[Run]:
        """Thread'in koşuları, yeniden eskiye; `status` Agent Protocol durumu (pending, running, …)."""
        ...

    async def last_thread_run(self, tenant_id: UUID, thread_id: UUID) -> Run | None: ...

    async def thread_activity(self, tenant_id: UUID, thread_ids: list[UUID] | None = None) -> dict[UUID, str]:
        """Boşta olmayan thread'ler: busy (kuyrukta / sürüyor) | interrupted (onay bekliyor) | error (son koşu
        hatalı). `thread_ids` verilmezse kiracının hepsi."""
        ...

    async def delete_run(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> bool | None:
        """Bitmiş koşuyu siler; koşu yoksa None, sürüyorsa False."""
        ...

    async def requeue(self, tenant_id: UUID, run_id: UUID, action_id: UUID, key_ref: str, key_sealed: str,
                      command: dict) -> Run | None:
        """Onayda duran koşu kararla arka planda sürer: interrupted → pending + iş, aynı transaction'da. Koşu bu
        işlem için beklemiyorsa (başka karar önce geldi) None. Koşu kararı verenin anahtarıyla sürer (`key_ref`):
        API'de aynı anahtar, görevde sahibine kararda basılan yeni görev anahtarı (OT O2)."""
        ...

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Claimed | Literal["busy"] | None:
        """Kuyruktaki koşuyu al: pending → running (ya da kurtarmada running kalır). Kuyruk koşusu değilse, iptal
        edildiyse ya da bittiyse None; thread'de başka koşu sürüyorsa "busy" (işçi bekleyip yeniden dener)."""
        ...

    async def status(self, tenant_id: UUID, run_id: UUID) -> str | None: ...


class RunIdempotency(Protocol):
    """`Idempotency-Key` (H20 adım 7c): platformun idempotency kaydı (platform sözleşmesi), kiracı başına."""

    async def reserve(self, tenant_id: UUID, scope: str, key: str, request_hash: str) -> dict | None:
        """Yeni ise None; tamamlanmışsa saklı yanıt; gövde farklı / ilk istek sürüyor → AppError."""
        ...

    async def complete(self, tenant_id: UUID, scope: str, key: str, response: dict) -> None: ...

    async def release(self, tenant_id: UUID, scope: str, key: str) -> None: ...


# Arka plan koşusu (H20 adım 7b, §15.13): runs-worker yürütür. DBOS'ta yalnızca kimlikler (§2); bölüm = koşunun
# thread'i. İş kimliği dağıtım başına tekil.
RUNS_APP, RUNS_QUEUE, RUN_WORKFLOW = "hisar-runs", "agent-runs", "harness.run_background"


def run_job(tenant_id: UUID, run_id: UUID, dispatch: str = "start", thread_id: UUID | None = None) -> Job:
    """Bölüm = thread (thread'de koşular sırayla, `enqueue`); /v1/runs koşusunun thread'i koşunun kendisi."""
    return Job(RUNS_APP, RUNS_QUEUE, RUN_WORKFLOW, f"run:{run_id}:{dispatch}", (tenant_id, run_id),
               partition=str(thread_id or run_id))


# Thread silme olayı (H20 adım 8c): harness tüketicisi runs-worker'da. Yayımcılar agent-service (thread silme ucu) ve
# ingest-worker (konuşma saklaması); apps.ingest_worker.ports'taki liste bununla aynı (servisler birbirini import etmez)
HARNESS_EVENTS_QUEUE, ON_THREAD_DELETED = "harness-events", "harness.on_thread_deleted"
ON_INSTALLATION_REMOVED = "harness.on_installation_removed"     # MP adım 4b; yayımcı portal-api (EVENT_SUBSCRIPTIONS)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription("conversations.thread_deleted", RUNS_APP, HARNESS_EVENTS_QUEUE, ON_THREAD_DELETED),
)


class Webhooks(Protocol):
    """Kurumun webhook adresleri ve teslim kaydı (göç 0041). Kiracı süzgeçli."""

    async def subscribers(self, tenant_id: UUID, event: str) -> list[UUID]: ...

    async def active_by_url(self, tenant_id: UUID, url: str) -> UUID | None:
        """Kurumun bu adresle kayıtlı ve etkin webhook'u (koşu başına webhook, H20 adım 8d)."""
        ...

    async def add_delivery(self, tenant_id: UUID, webhook_id: UUID, event: str, payload: dict) -> UUID:
        """Teslim kaydı ve teslim işi aynı transaction'da (H17): biri yazılıp diğeri kaybolamaz."""
        ...

    async def delivery(self, tenant_id: UUID, delivery_id: UUID) -> dict | None:
        """{url, secret, event, payload, attempts, status, webhook_id, webhook_status}"""
        ...

    async def record(self, tenant_id: UUID, delivery_id: UUID, ok: bool, attempts: int, error: str | None,
                     final: bool, suspend_after: int) -> bool:
        """Teslim sonucu; son başarısızlıkta webhook'un art arda hata sayacı; eşik aşılınca askıya alır (True)."""
        ...


class WebhookSender(Protocol):
    async def post(self, url: str, body: bytes, headers: dict[str, str]) -> tuple[bool, str | None]:
        """(2xx mi, hata özeti). Çıkış vekilinden; yönlendirme izlenmez."""
        ...

    async def aclose(self) -> None: ...


# --- Portal tarafı (webhook ayarı, dosya indirme): portalın kiracı işlemi -----------------------------------
class PortalHarnessUnit(Protocol):
    webhooks: WebhookSettings
    generated_files: GeneratedFiles
    audit: AuditLog
    jobs: Jobs

    async def effective_limits(self) -> Mapping[Limit, int]: ...


HarnessScope = Callable[[UUID], AbstractAsyncContextManager[PortalHarnessUnit]]


# --- Otonom görevler (OT O1, ADR-073): portalın kiracı işlemi ve DBOS zamanlayıcısı ----------------------------
class TaskRepository(Protocol):
    async def all(self) -> list[AgentTask]: ...
    async def get(self, task_id: UUID) -> AgentTask | None: ...
    async def create(self, draft: TaskDraft, owner_subject: str) -> AgentTask: ...
    async def update(self, task_id: UUID, draft: TaskDraft) -> AgentTask | None: ...
    async def delete(self, task_id: UUID) -> None: ...
    async def set_enabled(self, task_id: UUID, enabled: bool, reason: str | None) -> None: ...
    async def set_level(self, task_id: UUID, level: int, lowered_reason: str | None = None) -> None:
        """Kademe 3'e çıkış (onaylı istek) ya da kendiliğinden iniş (neden yazılır, OT O3)."""
        ...
    async def record_fire(self, task_id: UUID, run_id: UUID) -> None: ...
    async def count(self) -> int: ...

    async def recent_statuses(self, task_id: UUID, n: int) -> list[str]:
        """Son `n` koşunun durumu (yeniden eskiye; pending | running | interrupted | success | error)."""
        ...

    async def runs_today(self) -> int:
        """Kurumun bugün (Europe/Istanbul) başlayan görev koşuları (`task_runs_per_day`)."""
        ...

    async def history(self, task_id: UUID, limit: int) -> list[TaskRun]: ...

    async def awaiting(self, owner_subject: str | None) -> list[TaskApproval]:
        """Onay bekleyen görev işlemleri (OT O2, kademe 2)."""
        ...

    async def count_owned(self, owner_subject: str) -> int: ...
    async def add_event(self, task_id: UUID, body: dict, idempotency_key: str | None) -> tuple[UUID, bool]: ...
    async def set_trigger(self, task_id: UUID, secret_enc: str | None, url_hash: str | None) -> None: ...
    async def trigger_credentials(self, task_id: UUID) -> tuple[str | None, str | None]: ...
    async def event(self, event_id: UUID) -> dict | list | None: ...


class TaskScheduler(Protocol):
    """DBOS'un kendi zamanlayıcısı (create / pause / resume / delete / trigger_schedule); bağlam yalnızca kimlikler."""

    async def create(self, tenant_id: UUID, task_id: UUID, cron: str) -> None:
        """Geçersiz cron → AppError(task_schedule_invalid)."""
        ...

    async def replace(self, tenant_id: UUID, task_id: UUID, cron: str, enabled: bool) -> None: ...
    async def pause(self, task_id: UUID) -> None: ...
    async def resume(self, task_id: UUID) -> None: ...
    async def delete(self, task_id: UUID) -> None: ...
    async def trigger(self, task_id: UUID) -> None: ...


class TaskRunStarter(Protocol):
    async def start(self, key: str, assistant_slug: str, instructions: str) -> UUID:
        """Arka plan koşusu (`/v1/runs`, background) görev anahtarıyla; koşu kimliği. Hata → AppError."""
        ...

    async def act(self, key: str, run_id: UUID, action_id: UUID, approve: bool) -> None:
        """Onay bekleyen işleme karar (`/v1/runs/{id}/actions/{action}`, arka planda); sahibin görev anahtarıyla."""
        ...


class TaskUnit(Protocol):
    """Portalın kiracı işlemi: görevler + sahibinin kaydı (platform) + asistan (studio) + kurum takımı + denetim."""
    tasks: TaskRepository
    users: Members
    assistants: AssistantLookup
    tenants: TenantAccount
    audit: AuditLog
    jobs: Jobs

    async def effective_limits(self) -> Mapping[Limit, int]: ...


TaskScope = Callable[[UUID], AbstractAsyncContextManager[TaskUnit]]

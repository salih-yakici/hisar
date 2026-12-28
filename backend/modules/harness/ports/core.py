"""harness modülünün çekirdek portları (ANAYASA §4; M7: süreçten modüle): model geçidi, eşzamanlılık kapısı, arama,
bekleyen işlemler, MCP araçları, koşu kaydı ve deposu, dosya deposu, webhook; portalın kiracı işlemi birimi.
Sözleşmesi başka modülde olan portlar (connections, knowledge, platform, sandbox, studio; HS 4a) `X as X` importuyla
buradan yeniden dışa aktarılır."""
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal, Protocol
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.jobs import Job, Jobs, Subscription
from hisar_core.limits import Limit
from hisar_core.processes import RUNS_APP
from modules.connections.contract import CatalogTool as CatalogTool
from modules.connections.contract import McpServer as McpServer
from modules.connections.contract import ToolCatalog as ToolCatalog
from modules.conversations.contract import ThreadDeleted
from modules.harness.contract import (
    HARNESS_EVENTS_QUEUE,
    ON_THREAD_DELETED,
    RUN_WORKFLOW,
    RUNS_QUEUE,
    GeneratedFiles,
    WebhookSettings,
)
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.four_eyes import ActionStatus, WriteOutcome
from modules.harness.domain.run import Claimed, Reservation, Run
from modules.harness.domain.run_record import RunRecord
from modules.knowledge.contract import DocumentInfo as DocumentInfo
from modules.knowledge.contract import DocumentText as DocumentText
from modules.knowledge.contract import Library as Library
from modules.knowledge.contract import SearchGateway as SearchGateway
from modules.knowledge.contract import SearchHit as SearchHit
from modules.platform.contract import AuditLog as AuditLog
from modules.platform.contract import Members as Members
from modules.platform.contract import TenantAccount as TenantAccount
from modules.platform.contract import TenantGuard as TenantGuard
from modules.platform.contract import TenantLimits as TenantLimits
from modules.sandbox.contract import ExecOutcome as ExecOutcome
from modules.sandbox.contract import Sandboxes
from modules.sandbox.contract import SandboxPolicy as SandboxPolicy
from modules.studio.contract import AssistantCatalog as AssistantCatalog
from modules.studio.contract import AssistantLookup as AssistantLookup
from modules.studio.contract import StoredAssistant as StoredAssistant

Sandbox = Sandboxes  # harness'ın port adı (ADR-042)

class ModelGateway(Protocol):
    """Model çağrısı. Her metot CallerKey ister: servis anahtarıyla çağrı yapmanın yolu yok."""

    @property
    def outages(self) -> tuple[type[AppError], ...]:
        """Kesinti hatalarının türleri: yedek model yalnız bunlarda denenir (AHD)."""
        ...

    async def complete(self, caller: CallerKey, body: dict[str, Any]) -> dict[str, Any]: ...

    async def open_stream(self, caller: CallerKey, body: dict[str, Any]) -> AsyncIterator[bytes]:
        """Hata durumu akış BAŞLAMADAN yükselir."""
        ...

    async def stream_chat(self, caller: CallerKey, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        """Ayrıştırılmış akış parçaları (chat.completion.chunk); akış ortası hata AppError."""
        ...

    async def embed(self, caller: CallerKey, model: str, text: str) -> list[float]:
        """Tek metnin gömmesi (araç seçimi, ADR-048), müşterinin anahtarıyla. Ulaşılamazsa AppError."""
        ...


class Gate(Protocol):
    """Kiracı başına eşzamanlı ajan kapısı (agent_concurrency). Süreç içi ya da Redis (çok kopya, ADR-048).
    Sıra (ADR-087): `join` bilet ile sıraya girer ya da yer açıksa girer — 0 girdi, n > 0 sıradaki yeri (ilk gelen
    ilk girer); bekleyen düzenli `join` çağırır (yaşam sinyali), vazgeçen `cancel`.
    Kira (DZ3 A2, `domain/gate.py`): her giriş kimlikli bir kiradır; tutan `renew` ile tazeler, tazelenmeyen kira
    `LEASE_S` sonra düşer. `leave` yalnızca verilen kirayı siler (başka girişin kirası etkilenmez)."""

    async def enter(self, tenant_id: UUID, limit: int) -> str | None:
        """Yer varsa girer ve kira kimliğini döner; doluysa None."""
        ...

    async def join(self, tenant_id: UUID, limit: int, ticket: str) -> int:
        """0: girdi, kira kimliği biletin kendisi."""
        ...

    async def cancel(self, tenant_id: UUID, ticket: str) -> None: ...

    async def renew(self, tenant_id: UUID, lease: str) -> bool:
        """Kira duruyorsa süresini baştan başlatır; düşmüşse (süresi doldu, bırakıldı) False."""
        ...

    async def leave(self, tenant_id: UUID, lease: str) -> None:
        """İptale dayanıklı: çağıranın kapsamı iptal edilmiş olsa da (istemci koptu) tamamlanır."""
        ...


class Calculator(Protocol):
    """calculate aracı (docs/07): ifadeyi değerlendirir; hatada `domain.calculator.CalculationError`."""

    def calculate(self, expression: str) -> str: ...


@dataclass(frozen=True)
class PendingAction:
    """Onay bekleyen yazma işlemi (ADR-040). `arguments` yalnızca karar anına kadar saklanır."""
    id: UUID
    connection_slug: str
    tool: str
    arguments: dict[str, Any]
    expires_at: datetime
    thread_id: str | None = None          # sürdürülecek çalıştırma (ADR-044)
    created_at: datetime | None = None    # öneri ne zaman yazıldı (onayda bağlantının kuruluşuyla karşılaştırılır, ARC)
    user: str = ""                        # öneren: kart yalnız ona gösterilir (kurtarma, CY)
    assistant_slug: str = ""
    status: ActionStatus = ActionStatus.PENDING
    four_eyes: bool = False
    started: bool = False                 # dış çağrı için hak alındı (`start` ya da `record_auto`, CY)
    automatic: bool = False               # kart değil: `record_auto`'nun yazdığı onaysız yazma
    outcome: WriteOutcome | None = None   # başlamış çağrının sonucu (CY2); boş: sürüyor ya da bilinmiyor


class CallStart(StrEnum):
    """Dış çağrı hakkı (CY): bir işlem için en çok bir kez verilir."""
    GRANTED = "granted"      # hak şimdi alındı: çağrı yapılabilir
    ALREADY = "already"      # hak daha önce alınmış: çağrı gitmiş olabilir, yinelenmez
    REFUSED = "refused"      # hiç başlamadı ve bu yoldan başlayamaz (onaylı değil; otomatik yolda satır bir kart)


class PendingActions(Protocol):
    """Onaylı yazma (ADR-040): öneri ve karar. Karar atomik — bir işlem en çok bir kez çalışır."""

    async def propose(self, tenant_id: UUID, user: str, assistant_slug: str, connection_slug: str, tool: str,
                      arguments: dict[str, Any], ttl_s: int, *, thread_id: str | None = None,
                      tool_call_id: str | None = None, four_eyes: bool = False,
                      approvers: tuple[str, ...] = ()) -> PendingAction:
        """`four_eyes` (KK-B): kurum kuralı ikinci onay istedi; `approvers` kuraldan dondurulur."""
        ...

    async def find(self, tenant_id: UUID, thread_id: str, tool_call_id: str) -> PendingAction | None:
        """Aynı çalıştırmanın aynı araç çağrısı için yazılmış işlem (devamda öneri ikinci kez yazılmaz)."""
        ...

    async def decide(self, tenant_id: UUID, action_id: UUID, user: str, assistant_slug: str,
                     *, approve: bool, again: bool = False, edited: bool = False) -> PendingAction:
        """Bekleyen ve süresi geçmemiş, aynı kullanıcı + asistanın işlemi. Argümanlar silinir, dönen nesnede
        kalır. Yoksa AppError(mcp_action_not_found 404 / mcp_action_expired 410 / mcp_action_decided 409).
        `again`: düşen arka plan koşusu kurtarılıyor — aynı karar zaten yazılmışsa yeniden yazılmaz, işlem döner;
        onayda çağrısı başlamış `failed` işlem de (CY: ikinci kurtarma; hak dolu olduğundan çağrı doğmaz).
        Dört gözlü işlem (KK-B) ikinci onay gelmeden onaylanamaz (`four_eyes_waiting` 409), düzenlenemez
        (`four_eyes_no_edit` 422); ret her zaman serbest."""
        ...

    async def failed(self, tenant_id: UUID, action_id: UUID) -> None: ...

    async def finish(self, tenant_id: UUID, action_id: UUID, outcome: WriteOutcome) -> None:
        """Başlamış çağrının sonucu; `status` birlikte yazılır (`done` → approved, ötekiler → failed). Tek yönlü (CY2):
        `done` ve `error` değişmez, `no_reply` yalnız boşa yazılır ve geç gelen gerçek sonuç onun yerine geçer."""
        ...

    async def start(self, tenant_id: UUID, action_id: UUID) -> CallStart:
        """Onaylanmış işlemin dış çağrı hakkı, çağrıdan hemen önce (CY): tek seferlik, atomik."""
        ...

    async def record_auto(self, tenant_id: UUID, approver: str, assistant_slug: str, connection_slug: str,
                          tool: str, *, thread_id: str | None = None, tool_call_id: str | None = None) -> CallStart:
        """API `auto` kipinde onaysız çalışan yazma: çağrıdan önce işlem kaydı (onaylandı, başladı) + denetim; argüman
        yazılmaz. (thread, çağrı) ile tekil: aynı çağrının ikinci kaydı açılmaz. Anahtarsız çağrı her zaman yeni."""
        ...

    async def unknown_before(self, tenant_id: UUID, thread_id: str, connection_slug: str, tool: str) -> bool:
        """Thread'de bu aracın bir yazmasına cevap gelmedi ve araya insanın onayladığı, başarıyla çalışan bir işlem
        girmedi: sonraki yazma onaysız yapılmaz, kartı uyarır (CY, CY2)."""
        ...






class McpTools(Protocol):
    """LiteLLM MCP geçidi, MÜŞTERİNİN anahtarıyla (ADR-009/021): takım izni yalnızca kurumun açtığı araçları
    çağırtır. Araç listesi canlı alınmaz, katalogdan (ADR-048). Araç girdisi ve çıktısı loglanmaz (ANAYASA §7.7)."""

    async def call(self, caller: CallerKey, name: str, arguments: dict[str, Any], *,
                   per_user: bool = False) -> tuple[str, bool]:
        """(metin, hata mı). Ulaşılamazsa AppError(mcp_unreachable). `per_user` (ADR-072): çağrı kullanıcının kendi
        belirteciyle; bağlı değilse AppError(mcp_user_auth_required)."""
        ...




class BrowserMcp(Protocol):
    """Tarayıcılı sandbox oturumunun MCP istemcisi (TA, ADR-078). Tarayıcı durumu (açık sayfa) MCP oturumuna
    bağlıdır: `start` oturumu başlatır, `call` aynı oturuma her çağrıda yeni bağlantıyla döner (bağlantı koşu
    boyunca açık tutulmaz; oturum kimliğini sandbox-service saklar). Araç girdisi ve çıktısı loglanmaz (§7.7)."""

    async def start(self, url: str, headers: dict[str, str]) -> None:
        """Yeni tarayıcıda MCP oturumunu başlatır. Ulaşılamazsa AppError(browser_unavailable)."""
        ...

    async def call(self, url: str, headers: dict[str, str], tool: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        """(metin, hata mı)."""
        ...


class RunLog(Protocol):
    """Asistan koşu özeti (ADR-031): içeriksiz; yazılamazsa cevap etkilenmez."""

    async def record(self, tenant_id: UUID, run: RunRecord) -> None: ...


class UserTokens(Protocol):
    """Kişinin dönem token toplamı (KK aylık bütçe; `runs.user_subject`)."""

    async def month_tokens(self, tenant_id: UUID, subject: str, since: datetime) -> int: ...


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

    async def run_files(self, tenant_id: UUID, run_id: UUID) -> list[GeneratedFile]:
        """Koşunun teslim edilmiş, süresi dolmamış dosyaları (kurtarma, CY)."""
        ...

    async def read_generated(self, key: str) -> bytes | None: ...


# --- Çalıştırma API'si (ADR-046) -----------------------------------------------------------------------------------
class RunStore(Protocol):
    """Çalıştırma API'si koşuları (göç 0055 `runs`): kiracı süzgeçli; yalnızca başlatan anahtarın izi (key_ref)
    ile okunur."""

    async def create(self, tenant_id: UUID, key_ref: str, key_alias: str | None, model: str, status: str,
                     input: dict[str, Any]) -> Run: ...

    async def get(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> Run | None: ...

    async def get_task_run(self, tenant_id: UUID, run_id: UUID, task_id: UUID) -> Run | None:
        """Görev koşusu (OT O2): anahtarla değil görevle — sahibinin yeni görev anahtarı onay verebilsin."""
        ...

    async def update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict[str, Any] | None = None,
                     required_action: dict[str, Any] | None = None, error_code: str | None = None) -> Run: ...

    async def file(self, tenant_id: UUID, run_id: UUID, file_id: UUID) -> tuple[str, str, str] | None:
        """(ad, tür, nesne anahtarı) — dosya bu çalıştırmanınsa."""
        ...

    async def enqueue(self, tenant_id: UUID, run_id: UUID, key_ref: str, key_alias: str | None, model: str,
                      input: dict[str, Any], key_sealed: str, files: dict[str, str], *, limit: int,
                      thread_id: UUID | None = None, command: dict[str, Any] | None = None, channel: str = "api",
                      task_id: UUID | None = None, reservation: Reservation | None = None) -> Run | None:
        """Arka plan koşusu (pending) ve DBOS işi aynı transaction'da (`run_job`, bölüm = thread). Kiracının
        kuyruktaki + süren arka plan koşusu `limit`'e ulaştıysa None. `task_id`: otonom görevin koşusu (OT O1).
        `reservation` (CY2): anahtar, koşu ve anahtarın yanıtı tek işlemde, sınırdan önce bakılır; anahtar daha önce
        koşu açtıysa o koşu döner (`id` ≠ `run_id`), gövde farklıysa AppError. None dönerse anahtar ayrılmamıştır."""
        ...

    async def start_thread_run(self, tenant_id: UUID, run_id: UUID, thread_id: UUID, key_ref: str,
                               key_alias: str | None, model: str, input: dict[str, Any]) -> Run | None:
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
                      command: dict[str, Any]) -> Run | None:
        """Onayda duran koşu kararla arka planda sürer: interrupted → pending + iş, aynı transaction'da. Koşu bu
        işlem için beklemiyorsa (başka karar önce geldi) None. Koşu kararı verenin anahtarıyla sürer (`key_ref`):
        API'de aynı anahtar, görevde sahibine kararda basılan yeni görev anahtarı (OT O2)."""
        ...

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Claimed | Literal["busy"] | None:
        """Kuyruktaki koşuyu al: pending → running (ya da kurtarmada running kalır). Kuyruk koşusu değilse, iptal
        edildiyse ya da bittiyse None; thread'de başka koşu sürüyorsa "busy" (işçi bekleyip yeniden dener)."""
        ...

    async def status(self, tenant_id: UUID, run_id: UUID) -> str | None: ...

    async def find(self, tenant_id: UUID, run_id: UUID) -> Run | None:
        """İşçinin okuması, anahtarsız: kurtarılan iş koşuyu bitmiş bulursa bildirimi tamamlar (CY2)."""
        ...


class RunIdempotency(Protocol):
    """`Idempotency-Key` (H20 adım 7c): platformun idempotency kaydı (platform sözleşmesi), kiracı başına."""

    async def reserve(self, tenant_id: UUID, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        """Yeni ise None; tamamlanmışsa saklı yanıt; gövde farklı / ilk istek sürüyor → AppError."""
        ...

    async def complete(self, tenant_id: UUID, scope: str, key: str, response: dict[str, Any]) -> None: ...

    async def release(self, tenant_id: UUID, scope: str, key: str) -> None: ...


# Arka plan koşusu (H20 adım 7b, §15.13): runs-worker (`RUNS_APP`) yürütür. DBOS'ta yalnızca kimlikler (§2); bölüm =
# koşunun thread'i. İş kimliği dağıtım başına tekil. Kuyruk ve iş akışı adları harness sözleşmesinde.


def run_job(tenant_id: UUID, run_id: UUID, dispatch: str = "start", thread_id: UUID | None = None,
            task_id: UUID | None = None) -> Job:
    """Bölüm: görev (aynı görevin koşuları sırayla; her koşu kendi thread'inde, AM2) > thread (thread'de koşular
    sırayla) > koşunun kendisi (/v1/runs)."""
    return Job(RUNS_APP, RUNS_QUEUE, RUN_WORKFLOW, f"run:{run_id}:{dispatch}", (tenant_id, run_id),
               partition=str(task_id or thread_id or run_id))


# Thread silme olayı (H20 adım 8c): harness tüketicisi runs-worker'da. Yayımcılar agent-service (thread silme ucu) ve
# ingest-worker (konuşma saklaması); apps.ingest_worker.ports'taki liste bununla aynı (servisler birbirini import etmez)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription(ThreadDeleted.NAME, RUNS_APP, HARNESS_EVENTS_QUEUE, ON_THREAD_DELETED),
)


class Webhooks(Protocol):
    """Kurumun webhook adresleri ve teslim kaydı (göç 0041). Kiracı süzgeçli."""

    async def subscribers(self, tenant_id: UUID, event: str) -> list[UUID]: ...

    async def active_by_url(self, tenant_id: UUID, url: str) -> UUID | None:
        """Kurumun bu adresle kayıtlı ve etkin webhook'u (koşu başına webhook, H20 adım 8d)."""
        ...

    async def add_delivery(self, tenant_id: UUID, webhook_id: UUID, event: str, payload: dict[str, Any],
                           source_key: str | None = None) -> UUID | None:
        """Teslim kaydı ve teslim işi aynı transaction'da (H17): biri yazılıp diğeri kaybolamaz. `source_key` ile aynı
        (adres, olay, kaynak) ikinci kez yazılmaz → None (CY2)."""
        ...

    async def delivery(self, tenant_id: UUID, delivery_id: UUID) -> dict[str, Any] | None:
        """{url, secret, event, payload, attempts, status, webhook_id, webhook_status}"""
        ...

    async def record(self, tenant_id: UUID, delivery_id: UUID, *, ok: bool, attempts: int, error: str | None,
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
    @property
    def webhooks(self) -> WebhookSettings: ...
    @property
    def generated_files(self) -> GeneratedFiles: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def jobs(self) -> Jobs: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


HarnessScope = Callable[[UUID], AbstractAsyncContextManager[PortalHarnessUnit]]


# --- Otonom görevler (OT O1, ADR-073): portalın kiracı işlemi ve DBOS zamanlayıcısı ----------------------------

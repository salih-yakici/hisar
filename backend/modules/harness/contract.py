"""harness sözleşmesi (ANAYASA §2, B2; HS): asistan koşusu, Agent Protocol biçiminde (HS adım 4).

Adım 4b — pazaryeri genişleme noktaları (docs/planlar/MP.md §6):
- Ajan "kaynak + kimlik" ile çözülür (`assistant:<ad>` → studio). Kaynak eklemek harness'i değiştirmez.
- Çözülmüş ajan Agent Protocol'ün `Assistant` alan adlarını izler (`assistant_id`, `name`, `version`, `context`).
  Sözleşme yalnızca standart kütüphane kullandığından `langgraph_sdk` tipleri içe aktarılmaz; adlar aynıdır.
- Kiracının yapılandırma değerleri LangGraph'ın `context` kavramıdır; şeması JSON Schema olarak dışarı verilir
  (doğrulama ve JSON Schema üretimi harness uygulamasında, Pydantic ile).

H20 adım 10 (§15.3): portalın harness tablolarına erişimi (koşu istatistikleri ve izi, üretilen dosya, webhook
ayarları) bu sözleşmeden; SQL harness'in adaptörlerinde. Portal'ın kiracı işlemine `HarnessTablesFor` ile bağlanır.
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol, TypedDict
from uuid import UUID

from langgraph_sdk.schema import Command, StreamMode, StreamPart

from hisar_core.jobs import Job
from hisar_core.processes import PORTAL_APP, WEBHOOK_APP
from modules.studio.contract import Definition


# --- Değer kümeleri (DZ4 adım 5): kanal (kurum kuralı, yazma politikası, koşu kaydı, analitik), çalıştırmanın dış
# durumu (ADR-046; görev geçmişi de), koşu sonucu (ADR-031; cancelled: kullanıcı durdurdu), webhook ve teslim
class Channel(StrEnum):
    PORTAL, API, EMBED, EVAL, PREVIEW, TASK, VOICE = "portal", "api", "embed", "eval", "preview", "task", "voice"


class AgentRunStatus(StrEnum):
    QUEUED, RUNNING, REQUIRES_ACTION = "queued", "running", "requires_action"
    COMPLETED, FAILED, CANCELLED = "completed", "failed", "cancelled"


class RunOutcome(StrEnum):
    ANSWERED, NOT_FOUND, ERROR, CANCELLED = "answered", "not_found", "error", "cancelled"


class WebhookStatus(StrEnum):
    ACTIVE, SUSPENDED = "active", "suspended"       # suspended: art arda başarısız teslimden sonra


class DeliveryStatus(StrEnum):
    PENDING, DELIVERED, FAILED = "pending", "delivered", "failed"


# --- Yapılandırma şeması (kurumun ajanı kendi bilgileriyle ayarlaması) ------------------------------------------
# Alan türleri: düz değerler ve kiracının kayıtlarıyla doğrulananlar (koleksiyon kimliği, onaylı bağlantı adı).
# Yeni tür eklemek: buraya ad + harness'teki doğrulayıcı kayıt defterine bir satır.
FIELD_TYPES = ("text", "number", "boolean", "select", "collection", "connection")


@dataclass(frozen=True)
class ConfigField:
    key: str                              # context anahtarı (ör. "site")
    type: str                             # FIELD_TYPES
    label: str
    required: bool = False
    default: str | int | float | bool | None = None
    options: tuple[str, ...] = ()         # select
    minimum: float | None = None          # number
    maximum: float | None = None          # number
    max_length: int | None = None         # text
    help: str = ""

    def __post_init__(self) -> None:
        if self.type not in FIELD_TYPES:
            raise ValueError(f"bilinmeyen alan türü: {self.type}")
        if not self.key.isidentifier():
            raise ValueError(f"geçersiz alan anahtarı: {self.key}")
        if self.type == "select" and not self.options:
            raise ValueError("select alanı seçenek ister")


@dataclass(frozen=True)
class ConfigSchema:
    fields: tuple[ConfigField, ...] = ()

    def __post_init__(self) -> None:
        keys = [f.key for f in self.fields]
        if len(keys) != len(set(keys)):
            raise ValueError("yinelenen alan anahtarı")


# --- Ajan kaynağı -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ResolvedAgent:
    """Çalıştırılacak ajan. `sealed`: içerik (talimat, skill, yapılandırma şeması dışındaki tanım) kaynağın dışına
    çıkmaz — API, iz, log ve değerlendirme ayrıntısı tanımı taşımaz (pazaryeri, MP K3)."""
    assistant_id: str                     # "<kaynak>:<kimlik>", ör. assistant:sozlesme
    name: str
    version: int | str | None             # yayın sürümü, "draft", "test" ya da None (etkin yayın)
    definition: Definition
    collection_ids: tuple[UUID, ...] = ()
    skills_snapshot: dict[str, Any] | None = None   # yayın anındaki skill içerikleri; None = canlı depo
    context: Mapping[str, object] = field(default_factory=dict[str, object])   # kiracının yapılandırma değerleri
    config_schema: ConfigSchema = ConfigSchema()
    sealed: bool = False
    hide_tools: bool = False              # mühürlü ajanda bağlı sistem araç adları da gizli (paketin işareti, MK4)
    canary: str | None = None             # mühürlü talimata gömülü kurulum işareti; cevapta görülürse cevap kesilir
    allowed_groups: tuple[str, ...] = ()  # erişim (AY): boş = herkes; resolver kanal başına uygular
    archived: bool = False                # arşivde (AR): resolver hiçbir kanalda çalıştırmaz


AGENT_SORTS = ("name", "created_at", "updated_at")


def fold_name(text: str) -> str:
    """Ad aramasının karşılaştırma biçimi: küçük harf, Türkçe İ / I / ı / i ayrımı yok ("ik" → "İK Asistanı").
    Postgres karşılığı `translate(lower(x), 'ı', 'i')` (lower('İ') = 'i'; Python'da birleşik nokta kalır)."""
    return text.lower().replace("\u0307", "").replace("ı", "i")


@dataclass(frozen=True)
class AgentInfo:
    """Ajanın kimlik kartı (Agent Protocol `Assistant`): tanım yok, mühürlü ajanda da gösterilebilir."""
    assistant_id: str                     # "<kaynak>:<kimlik>"
    name: str
    description: str | None
    version: int | None
    created_at: datetime
    updated_at: datetime
    config_schema: ConfigSchema = ConfigSchema()


class ContextValidator(Protocol):
    """Kiracının yapılandırma değerleri (MP adım 3): biçim + kiracıdaki kayıtlar (koleksiyon, onaylı bağlantı).
    Geçersizse `AppError(config_invalid, 422)`, alan adlarıyla; değer metne dökülmez."""

    async def validate(self, tenant_id: UUID, schema: ConfigSchema, values: Mapping[str, object]) -> dict[str, object]:
        ...

    def json_schema(self, schema: ConfigSchema) -> dict[str, Any]:
        """Panelin ve Agent Protocol'ün (`context_schema`) okuduğu JSON Schema."""
        ...


class AgentSource(Protocol):
    """Bir ajan kaynağı (studio asistanı; sonra pazaryeri). `prefix` kayıt defterindeki ad (`assistant:<kimlik>`)."""

    prefix: str

    async def search(self, tenant_id: UUID, *, name: str | None, sort: str, descending: bool, limit: int,
                     offset: int) -> list[AgentInfo]:
        """Kiracının çağırabileceği ajanlar; `name` alt dize (`fold_name` ile), `sort` AGENT_SORTS."""
        ...

    async def count(self, tenant_id: UUID, name: str | None) -> int: ...

    async def describe(self, tenant_id: UUID, ident: str) -> AgentInfo | None: ...

    async def resolve(self, tenant_id: UUID, ident: str, version: int | str | None) -> ResolvedAgent | None:
        """Kiracının bu kimlikteki ajanı; yoksa ya da kiracı göremiyorsa None."""
        ...


# --- Koşu (HS adım 4c): Agent Protocol, durumsuz koşu (`/runs/wait`, `/runs/stream`) --------------------------
# Tipler `langgraph_sdk.schema`'dan (plan istisnası): akış parçası `StreamPart`, onay kararı `Command`
# (`{"resume": {"action_id", "decision"}}`). K4: yalnızca bugün kullanılan uçlar; `get` / `cancel` gerekince.
STREAM_MODES: tuple[StreamMode, ...] = ("messages-tuple", "custom", "values")   # metin parçası, araç adımı, son durum


class RunContext(TypedDict, total=False):
    """Koşunun bağlamı (Agent Protocol `context`). Gövdeyi portal kurar; son kullanıcı değiştiremez."""
    hisar_channel: str                    # "eval" (değerlendirme) | "preview" (gömme önizlemesi)
    hisar_eval: dict[str, Any]                      # değerlendirme: kayıtlı araç yanıtları (sahte araç ortamı, ADR-047)
    hisar_record: bool                    # değerlendirme kayıt kipi: okumalar canlı, yanıtlar döner
    hisar_workspace: str                  # kalıcı çalışma alanı = konuşma kimliği (ADR-053)
    hisar_summary: dict[str, Any]         # portal konuşmasının saklı özeti {text} (AM2); varsa geçmiş özetlenir
    hisar_embed_session: str              # gömme ziyaretçi oturumu
    hisar_embed_user: str
    hisar_embed_write: bool
    attachments: list[Any]                # ekli dosyalar (ADR-038): {name, text, raw_key}
    collection_ids: list[Any]                  # istenen koleksiyonlar (metin kimlik)
    draft: dict[str, Any]                           # taslak asistan: {definition, collection_ids}


class RunValues(TypedDict):
    """Koşunun son durumu (`values`): cevap iletisi, Hisar ayrıntısı (kaynaklar, adımlar, onay, dosyalar,
    bulunamadı, kayıtlı yanıtlar) ve kullanım."""
    messages: list[dict[str, Any]]                  # [{"type": "ai", "content": ...}]
    hisar: dict[str, Any]
    usage: dict[str, Any] | None


class Runs(Protocol):
    """Asistan koşusu. `key`: çağıranın kimliği (portal sohbet ya da gömme anahtarı); taşıma bilmez (B3)."""

    async def wait(self, key: str, assistant_id: str, messages: list[dict[str, Any]], context: RunContext,
                   command: Command | None = None) -> RunValues:
        """Bitene ya da onay gerekene kadar bekler. Hata `AppError` (koduyla)."""
        ...

    def stream(self, key: str, assistant_id: str, messages: list[dict[str, Any]], context: RunContext,
               command: Command | None = None) -> AsyncIterator[StreamPart]:
        """`metadata`, `messages` (metin), `custom` (adım), `values` (son durum), `error`, `end` parçaları."""
        ...


# --- Portalın harness tablolarına erişimi (H20 adım 10, §15.3) ---------------------------------------------------
# Kiracı işlemine bağlı (oturum + kiracı): portalın denetim, onay ve değerlendirme sözleşmeleriyle aynı desen.

# Tarayıcıda çalıştırılabilir / betik taşıyabilen türler (html, svg, js…) asla kendi türüyle dönmez
SAFE_TYPES = frozenset({
    "application/pdf", "text/csv", "text/plain", "application/json", "image/png", "image/jpeg",
    "application/zip",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
})


@dataclass(frozen=True)
class GeneratedFile:
    """Sandbox'ta üretilen dosya (ADR-042): yalnızca üreten kullanıcı (ya da kurum yöneticisi) indirir."""
    id: UUID
    user_subject: str
    assistant_slug: str
    name: str
    size: int
    content_type: str
    object_key: str
    created_at: datetime
    expires_at: datetime

    @property
    def served_type(self) -> str:
        return self.content_type if self.content_type in SAFE_TYPES else "application/octet-stream"


@dataclass(frozen=True)
class Webhook:
    id: UUID
    url: str
    events: tuple[str, ...]
    status: WebhookStatus
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class Delivery:
    id: UUID
    event: str
    status: DeliveryStatus
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None


@dataclass(frozen=True)
class GateLoad:
    """Kurumun ajan kapısının anlık yükü (ADR-087): çalışan kök koşu ve sırada bekleyen; içerik yok."""
    active: int
    waiting: int


class GateProbe(Protocol):
    """Operatör kokpiti: kurumların kapı yükü (salt okuma)."""

    async def load(self, tenant_ids: list[UUID]) -> dict[UUID, GateLoad]: ...


class RunStats(Protocol):
    """Asistan koşu özetleri ve koşu izi (ADR-031, ADR-050; `runs`): içeriksiz, yalnızca okuma."""

    async def per_assistant(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def daily(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def activity(self, start: date, end: date, timezone: str, slug: str | None = None) -> list[dict[str, Any]]:
        """Haftanın günü × saat, kurumun saat diliminde (`timezone`, IANA; DZ3 A5): dow 1–7, hour 0–23, runs."""
        ...

    async def channels_daily(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]:
        """Gün × kanal: day, channel, runs."""
        ...

    async def errors_by_category(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def guard_blocks(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def reliability(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def connections(self, start: date, end: date, slug: str | None = None) -> list[dict[str, Any]]: ...

    async def recent_errors(self, start: date, end: date, limit: int,
                            slug: str | None = None) -> list[dict[str, Any]]: ...

    async def list_runs(self, start: date, end: date, slug: str | None, channel: str | None, finish: str | None,
                        limit: int, before: datetime | None = None) -> list[dict[str, Any]]: ...

    async def get_run(self, run_id: UUID) -> dict[str, Any] | None: ...

    async def end_users(self, start: date, end: date, limit: int) -> list[dict[str, Any]]:
        """Son kullanıcı kırılımı (API koşuları): end_user, runs, prompt_tokens, completion_tokens, errors, last_at."""
        ...

    async def users(self, start: date, end: date, limit: int) -> list[dict[str, Any]]:
        """Portal üyesi (KK): user_subject, runs, prompt_tokens, completion_tokens, errors, assistants, last_at."""
        ...

    async def value(self, start: date, end: date) -> list[dict[str, Any]]:
        """Değer raporu (KK-C): assistant_slug, done, task_runs, people (değerlendirme / önizleme hariç)."""
        ...

    async def tokens_since(self, since: datetime, subject: str | None = None) -> dict[str, int]:
        """Kişi başına `since`'ten bu yana token (KK; `subject` verilirse yalnızca o kişi)."""
        ...


class ActionWriteCounts(Protocol):
    """Değer raporu (KK-C; `mcp_pending_actions`, `task_auto_writes`): kurumun bağlı sistemlere yazdığı işlemler."""

    async def write_counts(self, start: datetime, end: datetime) -> tuple[dict[str, tuple[int, int]], int]:
        """(asistan kısa adı → (çalıştırılan, reddedilen), görevin onaysız yazma toplamı)."""
        ...


class GeneratedFiles(Protocol):
    async def get(self, file_id: UUID) -> GeneratedFile | None: ...


class WebhookSettings(Protocol):
    """Kurumun webhook'ları ve teslim kaydı (göç 0041, ADR-048)."""

    async def list(self) -> list[Webhook]: ...

    async def get(self, webhook_id: UUID) -> Webhook | None: ...

    async def create(self, url: str, events: tuple[str, ...], secret: str, actor: str) -> UUID: ...

    async def delete(self, webhook_id: UUID) -> None: ...

    async def set_secret(self, webhook_id: UUID, secret: str) -> None: ...

    async def activate(self, webhook_id: UUID) -> None: ...

    async def add_delivery(self, webhook_id: UUID, event: str, payload: dict[str, Any]) -> UUID:
        """Ön koşul: webhook çağıranın kurumunda olmalı; değilse yazım reddedilir, hata türü tanımsız (göç 0041
        bileşik FK). Çağıran kimliği kendi kurumunun listesinden alır."""
        ...

    async def deliveries(self, webhook_id: UUID, limit: int) -> list[Delivery]: ...


class HarnessTables(Protocol):
    runs: RunStats
    generated_files: GeneratedFiles
    webhooks: WebhookSettings
    tasks: Any                     # TaskRepository (harness.ports; OT O1) — portalın kiracı işleminde
    workload: Any                  # studio'nun AssistantWorkload'u (AR)
    actions: Any                   # ActionApprovalRepository (harness.ports; KK-B dört göz)
    memory: Any                    # kullanıcı ve asistan belleği (harness; AM5)


# --- Otonom görevler (OT O1): zamanlanmış iş akışı portal-api'de (görev anahtarını yalnızca o basar) ---------
TASK_APP = PORTAL_APP
TASK_QUEUE, TASK_WORKFLOW, TASKS_CLASS = "harness.tasks", "harness.run_task", "harness.tasks"  # run_task sınıfsız
ON_TENANT_TIMEZONE_CHANGED = "harness.on_tenant_timezone_changed"   # platform olayı: cron kayıtları (DZ3 A5)
TASK_ONCE_WORKFLOW = "harness.run_task_once"     # tek seferlik tetik (Uygula, olay; OT O2): argümanlar yalnızca kimlik

# --- Arka plan koşusu ve harness olayları (H20 adım 7b, 8c; AM5; MP adım 4b): runs-worker (`processes.RUNS_APP`) ----
RUNS_QUEUE, RUN_WORKFLOW, RUNS_CLASS = "harness.runs", "harness.run_background", "harness.runs"
HARNESS_EVENTS_QUEUE = EVENTS_CLASS = "harness.events"
ON_THREAD_DELETED = "harness.on_thread_deleted"                 # conversations.thread_deleted tüketicisi
ON_USER_REMOVED = "harness.on_user_removed"                     # AM5: üyenin kişisel belleği silinir
ON_ASSISTANT_SLUG_RETIRED = "harness.on_assistant_slug_retired"  # AM5: silinen asistanın belleği
ON_INSTALLATION_REMOVED = "harness.on_installation_removed"     # MP adım 4b; yayımcı portal-api (EVENT_SUBSCRIPTIONS)


# (açık transaction, kiracı) → HarnessTables
HarnessTablesFor = Callable[[Any, UUID], HarnessTables]


# --- Webhook teslimi (ADR-048): iş agent-service'in webhook-worker'ında; portalın "deneme" teslimi bu işi kuyruğa koyar
WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, WEBHOOK_CLASS = "harness.webhook", "harness.deliver_webhook", "harness.webhook"


def webhook_job(tenant_id: UUID, delivery_id: UUID) -> Job:
    return Job(WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, f"wh:{delivery_id}", (tenant_id, delivery_id))


# --- İş akışı → DBOS sınıfı (ADR-096; *_CLASS kuyruk adlarının yanında): üretici istemci sınıfa ve örneğe çözer ---
WORKFLOW_CLASSES: Mapping[str, str] = {
    TASK_ONCE_WORKFLOW: TASKS_CLASS, ON_TENANT_TIMEZONE_CHANGED: TASKS_CLASS, RUN_WORKFLOW: RUNS_CLASS,
    WEBHOOK_WORKFLOW: WEBHOOK_CLASS, ON_THREAD_DELETED: EVENTS_CLASS, ON_USER_REMOVED: EVENTS_CLASS,
    ON_ASSISTANT_SLUG_RETIRED: EVENTS_CLASS, ON_INSTALLATION_REMOVED: EVENTS_CLASS}


"""agent-service'in dış dünyaya bağımlılıkları. Servisler yalnızca bunları bilir."""
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from agent_service.domain.caller import CallerKey
from agent_service.domain.run import Run
from agent_service.domain.run_record import RunRecord
from hisar_core.assistants import Definition
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from hisar_core.skills import Skill
from hisar_core.tool_rules import ToolRule


class KeyVerifier(Protocol):
    async def verify(self, key: str) -> CallerKey:
        """Anahtarı doğrular; geçersizse AppError yükseltir."""
        ...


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


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        """Kiracının etkin kısıt değeri (kiracı değeri ?? platform varsayılanı)."""
        ...


class TenantGuard(Protocol):
    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        """(durum, litellm_team_id) ya da kiracı yoksa None."""
        ...


@dataclass(frozen=True)
class SearchHit:
    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class DocumentInfo:
    id: UUID
    collection_id: UUID
    filename: str
    page_count: int | None
    chunk_count: int


@dataclass(frozen=True)
class DocumentText:
    info: DocumentInfo
    sections: tuple[tuple[tuple[str, ...], int | None, str], ...]   # (heading_path, page_from, içerik)


class DocumentSearch(Protocol):
    """rag-service. Sorgu gömmesi çağıranın anahtarıyla (ADR-009)."""

    async def search(self, caller: CallerKey, collection_ids: tuple[UUID, ...], query: str,
                     top_k: int) -> list[SearchHit]: ...


class DocumentLibrary(Protocol):
    """Kiracının dokümanları — her çağrı kiracı + koleksiyon + grup süzgeçli (ANAYASA §7.1)."""

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]: ...

    async def collection_grants(self, tenant_id: UUID,
                                collection_ids: tuple[UUID, ...]) -> tuple[tuple[UUID, ...], tuple[str, ...]]:
        """Asistana bağlı koleksiyonlar API anahtarı için yetkidir (docs/03): kiracıda var olanlar ve
        erişim gruplarının birleşimi (parça ACL'i bu gruplarla geçer)."""
        ...

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]: ...

    async def collection_names(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> tuple[str, ...]:
        """"Bulamadım" cevabında aranan koleksiyonlar (yalnızca çağıranın zaten erişebildikleri)."""
        ...

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        ...


@dataclass(frozen=True)
class StoredAssistant:
    slug: str
    name: str
    definition: Definition
    collection_ids: tuple[UUID, ...]
    skills_snapshot: dict | None = None   # yayın anındaki skill içerikleri (ADR-043/045); None = canlı depo


@dataclass(frozen=True)
class McpServer:
    """Kiracının onaylı MCP bağlantısı (göç 0014): asistan tanımındaki kısa ad → LiteLLM sunucu adı."""
    slug: str
    name: str
    server_name: str
    write_tools: tuple[str, ...] = ()     # kurumun onaylı yazma için açtığı araçlar (ADR-040)
    context: str | None = None            # kurumun bağlantı bilgisi (site, varsayılan proje…), talimata eklenir
    catalog_slug: str | None = None       # katalog kartı: araç sonucu ipuçları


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
                     approve: bool) -> PendingAction:
        """Bekleyen ve süresi geçmemiş, aynı kullanıcı + asistanın işlemi. Argümanlar silinir, dönen nesnede
        kalır. Yoksa AppError(mcp_action_not_found 404 / mcp_action_expired 410 / mcp_action_decided 409)."""
        ...

    async def failed(self, tenant_id: UUID, action_id: UUID) -> None: ...

    async def record_auto(self, tenant_id: UUID, approver: str, assistant_slug: str, connection_slug: str,
                          tool: str) -> None:
        """API `auto` kipinde onaysız çalışan yazma: işlem kaydı (onaylandı) + denetim; argüman yazılmaz."""
        ...


@dataclass(frozen=True)
class CatalogTool:
    """Araç kataloğundan (ADR-048) bir araç: kurumca açılmış (okuma ya da onaylı yazma)."""
    connection: str           # bağlantı kısa adı
    name: str                 # sunucudaki ad (önek yok)
    description: str
    input_schema: dict
    embedded: bool = True     # gömmesi var mı (yoksa sıralanamaz, yine verilir)


class McpDirectory(Protocol):
    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]: ...

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        """Asistanın bağlantılarında kurumca açılmış araçlar (onaylı bağlantı; okuma + yazma listesi)."""
        ...

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        """Kosinüs benzerliğine göre (bağlantı, araç, benzerlik 0–1), yalnızca açılmış ve gömülü araçlar."""
        ...

    async def rules(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[ToolRule]:
        """Kurumun araç kuralları (ADR-049), yalnızca bu bağlantılarınkiler, sırayla."""
        ...

    async def record_rule(self, tenant_id: UUID, rule_id: UUID, tool: str, effect: str) -> None:
        """Denetim kaydı `tool_rule.applied` (argüman yok, ANAYASA §7.7)."""
        ...


class McpTools(Protocol):
    """LiteLLM MCP geçidi, MÜŞTERİNİN anahtarıyla (ADR-009/021): takım izni yalnızca kurumun açtığı araçları
    çağırtır. Araç listesi canlı alınmaz, katalogdan (ADR-048). Araç girdisi ve çıktısı loglanmaz (ANAYASA §7.7)."""

    async def call(self, caller: CallerKey, name: str, arguments: dict) -> tuple[str, bool]:
        """(metin, hata mı). Ulaşılamazsa AppError(mcp_unreachable)."""
        ...


class AssistantStore(Protocol):
    """Kiracının asistanları (tablo, göç 0011). Kiracı süzgeçli."""

    async def get(self, tenant_id: UUID, slug: str, version: int | str | None = None) -> StoredAssistant | None:
        """`None`: etkin yayın (yayınlanmamışsa None) · `"draft"`: taslak · `int`: o yayın sürümü (ADR-043)."""
        ...

    async def general(self, tenant_id: UUID) -> tuple[bool, str]:
        """Genel asistan ayarı (göç 0028, ADR-037): (açık mı, kurum talimatı). Satır yoksa (True, "")."""
        ...

    async def tenant_instructions(self, tenant_id: UUID) -> str:
        """Kurum talimatı (göç 0034): kurumun bütün asistanlarına; yoksa boş."""
        ...

    async def tenant_skills(self, tenant_id: UUID, slugs: tuple[str, ...]) -> dict[str, Skill]:
        """Kurumun yayınlanmış skill'leri (göç 0037, ADR-045), yalnızca istenen kısa adlar; etkin sürüm."""
        ...


class RunLog(Protocol):
    """Asistan koşu özeti (ADR-031): içeriksiz; yazılamazsa cevap etkilenmez."""

    async def record(self, tenant_id: UUID, run: RunRecord) -> None: ...


# --- Sandbox (ADR-042) -----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ExecOutcome:
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    truncated: bool


class Sandbox(Protocol):
    """sandbox-service (iç ağ, servis belirteci). Oturum = kısa ömürlü, ağsız, yalıtılmış konteyner."""

    async def open(self, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                   domains: tuple[str, ...] = ()) -> tuple[str, str]:
        """(oturum kimliği, yalıtım: gvisor | runc-dev). `domains`: ağ izin listesi (ADR-053); boş = ağsız."""
        ...

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str],
                   timeout_s: int | None = None) -> ExecOutcome: ...

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> None: ...

    async def get_file(self, tenant_id: UUID, session_id: str, path: str) -> bytes | None: ...

    async def list_files(self, tenant_id: UUID, session_id: str, path: str) -> list[tuple[str, int]]: ...

    async def close(self, tenant_id: UUID, session_id: str) -> None: ...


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

    async def load_workspace(self, tenant_id: UUID, workspace: UUID, max_age_s: int) -> bytes | None:
        """Konuşmanın kalıcı çalışma alanı (ADR-053): son kayıt `max_age_s`'den yeniyse arşiv, yoksa None."""
        ...

    async def save_workspace(self, tenant_id: UUID, workspace: UUID, data: bytes) -> None: ...


class SandboxDomains(Protocol):
    """Kurumun sandbox ağ izin listesi (göç 0046, RLS)."""

    async def list(self, tenant_id: UUID) -> tuple[str, ...]: ...


# --- Çalıştırma API'si (ADR-046) -----------------------------------------------------------------------------------
class RunStore(Protocol):
    """api_runs (göç 0039): kiracı süzgeçli; yalnızca başlatan anahtarın izi (key_ref) ile okunur."""

    async def create(self, tenant_id: UUID, key_ref: str, key_alias: str | None, model: str, status: str,
                     input: dict) -> Run: ...

    async def get(self, tenant_id: UUID, run_id: UUID, key_ref: str) -> Run | None: ...

    async def update(self, tenant_id: UUID, run_id: UUID, status: str, output: dict | None = None,
                     required_action: dict | None = None, error_code: str | None = None) -> Run: ...

    async def file(self, tenant_id: UUID, run_id: UUID, file_id: UUID) -> tuple[str, str, str] | None:
        """(ad, tür, nesne anahtarı) — dosya bu çalıştırmanınsa."""
        ...

    async def claim(self, tenant_id: UUID, run_id: UUID) -> Run | None:
        """queued → running atomik (çok kopyada tek işçi, ADR-048)."""
        ...

    async def status(self, tenant_id: UUID, run_id: UUID) -> str | None: ...


class RunQueue(Protocol):
    """Arka plan çalıştırma kuyruğu (Redis + Arq, ADR-048). H20'ye kadar Arq'ta (H17 K1); webhook teslimi DBOS'ta."""

    async def enqueue_run(self, job_id: str, payload: dict) -> None: ...


# Webhook teslim işi (H17): webhook-worker yürütür; sözleşme portal_api.ports ile aynı (servisler birbirini import
# etmez)
WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW = "hisar-webhook", "webhook", "harness.deliver_webhook"


def webhook_job(tenant_id: UUID, delivery_id: UUID) -> Job:
    return Job(WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, f"wh:{delivery_id}", (tenant_id, delivery_id))


class Webhooks(Protocol):
    """Kurumun webhook adresleri ve teslim kaydı (göç 0041). Kiracı süzgeçli."""

    async def subscribers(self, tenant_id: UUID, event: str) -> list[UUID]: ...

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

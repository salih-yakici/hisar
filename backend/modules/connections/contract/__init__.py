"""connections sözleşmesi (ANAYASA §2, B2; HS): bağlantılar, araç kataloğu, kurum kuralları.

Okuma sözleşmesi `ToolCatalog`: harness'in bağlantıları, araçları ve kurum kurallarını okuduğu tek yol (HS 4a).

M3: kurum kurallarının biçimi + değerlendirmesi (ADR-049; harness çalışma anında) `rules.py`'de, saf; buradan
`X as X` importuyla dışa açık (yeniden dışa aktarım). Argüman örüntüleri evaluation sözleşmesinde (ADR-047).
Kural doğrulaması modülün domain'inde.

Sözleşme paketi (M4 emsali): servis Protocol'leri `services.py`, iş akışı / kuyruk adları ve iş kurucuları `jobs.py`;
hepsi buradan `X as X` ile dışa açık, diğer modüller yalnızca `modules.connections.contract` import eder.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from hisar_core.digest import canonical_digest
from modules.connections.contract.jobs import EVENTS_CLASS as EVENTS_CLASS
from modules.connections.contract.jobs import ON_USER_REMOVED as ON_USER_REMOVED
from modules.connections.contract.jobs import PROVISION_CLASS as PROVISION_CLASS
from modules.connections.contract.jobs import PROVISION_WORKFLOW as PROVISION_WORKFLOW
from modules.connections.contract.jobs import TEAM_CLASS as TEAM_CLASS
from modules.connections.contract.jobs import TEAM_SYNC_APP as TEAM_SYNC_APP
from modules.connections.contract.jobs import TEAM_SYNC_QUEUE as TEAM_SYNC_QUEUE
from modules.connections.contract.jobs import TEAM_SYNC_WORKFLOW as TEAM_SYNC_WORKFLOW
from modules.connections.contract.jobs import WORKFLOW_CLASSES as WORKFLOW_CLASSES
from modules.connections.contract.jobs import provision_job as provision_job
from modules.connections.contract.jobs import provision_job_id as provision_job_id
from modules.connections.contract.jobs import team_sync_job as team_sync_job
from modules.connections.contract.rules import ALL_TOOLS as ALL_TOOLS
from modules.connections.contract.rules import APPROVERS_MAX as APPROVERS_MAX
from modules.connections.contract.rules import AUTO_CHANNELS as AUTO_CHANNELS
from modules.connections.contract.rules import CHANNELS as CHANNELS
from modules.connections.contract.rules import CONDITIONS_MAX as CONDITIONS_MAX
from modules.connections.contract.rules import EFFECTS as EFFECTS
from modules.connections.contract.rules import FIELD_MAX as FIELD_MAX
from modules.connections.contract.rules import LIST_MAX as LIST_MAX
from modules.connections.contract.rules import MESSAGE_MAX as MESSAGE_MAX
from modules.connections.contract.rules import OPS as OPS
from modules.connections.contract.rules import RULE_NAME_MAX as RULE_NAME_MAX
from modules.connections.contract.rules import SECOND_CHANNELS as SECOND_CHANNELS
from modules.connections.contract.rules import VALUE_MAX as VALUE_MAX
from modules.connections.contract.rules import Condition as Condition
from modules.connections.contract.rules import ToolRule
from modules.connections.contract.rules import Verdict as Verdict
from modules.connections.contract.rules import applies as applies
from modules.connections.contract.rules import condition_holds as condition_holds
from modules.connections.contract.rules import evaluate as evaluate
from modules.connections.contract.services import ApiConnections as ApiConnections
from modules.connections.contract.services import ApiOperations as ApiOperations
from modules.connections.contract.services import ConnectionAccess as ConnectionAccess
from modules.connections.contract.services import ConnectionHealth as ConnectionHealth
from modules.connections.contract.services import McpConnections as McpConnections
from modules.connections.contract.services import McpLookup as McpLookup
from modules.connections.contract.services import McpOAuthLinks as McpOAuthLinks
from modules.connections.contract.services import McpUserLinks as McpUserLinks
from modules.connections.contract.services import ToolRuleLookup as ToolRuleLookup
from modules.connections.contract.services import ToolRules as ToolRules
from modules.connections.contract.values import (
    ApiSourceKind,
    ConnectionKind,
    ConnectionStatus,
    HealthSource,
    HealthStatus,
    IdentityMode,
    ProvisionStatus,
    RuleOutcome,
)
from modules.connections.contract.values import OperationKind as OperationKind

# Bağlı sistemin araç çıktısından modele giden en çok metin (karakter). MCP istemcisi (harness) ve REST köprüsü
# (api-bridge) aynı sınırı uygular.
TOOL_OUTPUT_LIMIT = 8000
# Araç tanımı başına şablon payı (token): katalogdaki şema maliyeti (connections) ve asistanın şema bütçesi (harness,
# ADR-048) aynı payı ekler
TOOL_OVERHEAD_TOKENS = 20
# MCP aracı hata kodları (araç okuma ve çağırma; harness da kullanır): tek tanım
MCP_UNREACHABLE = ("mcp_unreachable", 502, "MCP sunucusuna ulaşılamadı ya da araçları okunamadı")
MCP_USER_AUTH_REQUIRED = ("mcp_user_auth_required", 409, "Bu bağlantı için önce kendi hesabını bağla")
# Geçidin MCP çağrısını kestiği süre (sn): sunucu kaydı bunu yazar, harness kendi sınırını bunun üstüne çıkarmaz (CY2);
# geçit önce keserse cevapsızlık sıradan hatadan ayrılamaz
MCP_CALL_TIMEOUT_S = 30
# Araç sonucunun `_meta`'sı: köprü isteği gönderdi, sistemden cevap alamadı (işlem yapılmış olabilir). Yalnızca
# `isError` ile ve tam bu değerle anlamlı; başka değer yok sayılır
MCP_OUTCOME_META = "hisar/outcome"
MCP_NO_REPLY = "no_reply"




# --- Okuma sözleşmesi: harness'in araç kataloğu ve kurum kuralları (HS adım 4a) ----------------------------------


@dataclass(frozen=True)
class McpServer:
    """Kiracının onaylı MCP bağlantısı (göç 0014): asistan tanımındaki kısa ad → LiteLLM sunucu adı."""
    slug: str
    name: str
    server_name: str
    write_tools: tuple[str, ...] = ()     # kurumun onaylı yazma için açtığı araçlar (ADR-040)
    context: str | None = None            # kurumun bağlantı bilgisi (site, varsayılan proje…), talimata eklenir
    catalog_slug: str | None = None       # katalog kartı: araçların okunur adları
    identity_mode: IdentityMode = IdentityMode.TENANT
    user_server_name: str | None = None   # karma kipte yazma araçlarının sunucusu (kullanıcı kimliği)
    allowed_groups: tuple[str, ...] = ()  # kullanabilen gruplar (YT3 K9): boş = herkes; dışındakine araç verilmez
    created_at: datetime | None = None    # bağlantı ne zaman kuruldu (aynı kısa adla yeniden kurulan ayırt edilir)

    def server_for(self, *, write: bool) -> str:
        """Aracın çağrıldığı LiteLLM sunucusu: karma kipte yazma kullanıcı kimliğiyle ikinci sunucudan."""
        return self.user_server_name if write and self.user_server_name else self.server_name

    def per_user(self, *, write: bool) -> bool:
        """Çağrı kullanıcının kendi belirteciyle mi (bağlı değilse "hesabını bağla")."""
        return not IdentityMode(self.identity_mode).tenant_credentials or (
            IdentityMode(self.identity_mode).second_server and write)


@dataclass(frozen=True)
class CatalogTool:
    """Araç kataloğundan (ADR-048) bir araç: kurumca açılmış (okuma ya da onaylı yazma)."""
    connection: str           # bağlantı kısa adı
    name: str                 # sunucudaki ad (önek yok)
    description: str
    input_schema: dict[str, Any]
    embedded: bool = True     # gömmesi var mı (yoksa sıralanamaz, yine verilir)
    title: str | None = None  # sunucunun verdiği okunur ad (MCP `title`); adımda katalog etiketi yoksa

class ToolCatalog(Protocol):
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


# --- Araç kataloğu (ADR-048): gömülen araç metni — katalog gömmesi ve ölçüm (evals/tools) aynı biçimi kullanır ---


def tool_text(connection: str, title: str, description: str, context: str | None = None) -> str:
    """Aracın gömülen metni: bağlantı adı (+ kurumun bağlantı bilgisi: site, proje anahtarları) + başlık + açıklama.
    Bağlantı bilgisi soruyla sistemi eşler (ör. "SCRUM'daki hatalar" → Jira); ölçüm evals/tools."""
    where = f"{connection} ({' '.join(context.split())[:300]})" if context else connection
    return f"{where} · {title}: {description}"[:2000]


# --- Bağlantılar (ADR-021 MCP, ADR-051 REST API): portal ve ops-api router'larının kullandığı tipler ve servisler ---

Hosting = Literal["on-prem", "cloud"]
# api_key: X-API-Key başlığı; basic: sır "kullanıcı:anahtar", LiteLLM base64'ler (Atlassian Cloud, ADR-040)
Auth = Literal["none", "bearer", "api_key", "basic", "oauth"]


@dataclass(frozen=True)
class CatalogServer:
    slug: str
    name: str
    vendor: str
    category: str
    hosting: Hosting
    data_leaves: bool
    connectable: bool
    auth: Auth
    description: str
    url: str | None = None
    dev_only: bool = False
    # Bağlantı bağlamı (ör. Atlassian site adresi): formdaki etiket, örnek ve zorunluluk
    context_label: str | None = None
    context_placeholder: str | None = None
    context_required: bool = False
    skills: tuple[str, ...] = ()          # önerilen platform skill'leri (ADR-045)
    logo: str | None = None               # frontend/public/mcp-logos altındaki dosya (CSP: yalnızca kendi adresimiz)


@dataclass(frozen=True)
class Health:
    """Son denetimin ya da kullanımın sonucu (ARC): yalnızca durum, kısa neden kodu, süre ve zaman. Ham yanıt ya da hata
    metni hiçbir yerde saklanmaz."""
    status: HealthStatus = HealthStatus.UNKNOWN
    reason: str | None = None                # kısa kod: küçük harf, rakam, alt çizgi
    latency_ms: int | None = None
    checked_at: datetime | None = None       # yazarken yok sayılır: zamanı veritabanı verir
    source: HealthSource | None = None       # yalnızca REST işleminde


@dataclass(frozen=True)
class McpConnection:
    id: UUID
    slug: str
    name: str
    catalog_slug: str | None
    url: str
    hosting: Hosting
    status: ConnectionStatus
    review_note: str | None
    server_id: str | None
    server_name: str
    enabled_tools: tuple[str, ...]
    created_at: datetime
    reviewed_at: datetime | None
    write_tools: tuple[str, ...] = ()      # onaylı yazma (ADR-040)
    context: str | None = None             # asistanlara verilen bağlantı bilgisi (site, proje…)
    kind: ConnectionKind = ConnectionKind.MCP
    identity_mode: IdentityMode = IdentityMode.TENANT
    user_server_id: str | None = None      # karma kipte kullanıcı kimlikli ikinci sunucu
    user_server_name: str | None = None
    catalog_subject: str | None = None     # araç listesini kendi hesabıyla okuyan yönetici (kullanıcı / karma kip)
    allowed_groups: tuple[str, ...] = ()   # kullanabilen gruplar (YT3 K9); yönetim connections.manage'de
    provision_status: ProvisionStatus = ProvisionStatus.READY
    health: Health = Health()              # MCP bağlantısının durumu; REST'te uçlarından türetilir
    operation_count: int | None = None     # yalnızca REST; None: uçları okunmadı (`health` da türetilmedi)

    # Kimlik kipi kararları (ADR-072): çağıranlar `identity_mode`'u karşılaştırmaz.
    def links_users(self) -> bool:
        """Kullanıcılar kendi hesabını bağlar (kullanıcı / karma kip)."""
        return IdentityMode(self.identity_mode).links_users

    def tenant_credentials(self) -> bool:
        """Kurum kimliği var; kullanıcı kipinde yok (araç listesi yöneticinin hesabıyla okunur)."""
        return IdentityMode(self.identity_mode).tenant_credentials

    def second_server(self) -> bool:
        """Kullanıcı kimlikli ikinci LiteLLM sunucusu (karma kip)."""
        return IdentityMode(self.identity_mode).second_server

    def user_server(self) -> str | None:
        """Kullanıcı belirtecinin saklandığı LiteLLM sunucusu: karma kipte ikinci sunucu, değilse bağlantınınki."""
        return self.user_server_id if self.second_server() else self.server_id


@dataclass(frozen=True)
class McpTool:
    name: str                 # sunucudaki ad (LiteLLM öneki olmadan)
    title: str | None
    description: str
    read_only: bool           # yalnızca sunucu readOnlyHint: true dediyse
    destructive: bool = False  # sunucu destructiveHint: true dediyse (silme vb.) — hiç açılamaz
    schema_tokens: int = 0     # tanımın (açıklama + girdi şeması) modele maliyeti, yaklaşık token
    input_schema: dict[str, Any] | None = None   # girdi şeması (araç kataloğu, ADR-048)

    @property
    def schema_hash(self) -> str:
        """Açıklama + şema özeti: değişince katalogdaki gömme yenilenir, kayıtlı senaryo uyarılır."""
        return canonical_digest({"d": self.description, "s": self.input_schema or {}})[:32]


@dataclass(frozen=True)
class ApiSource:
    kind: ApiSourceKind
    spec_text: str | None = None
    spec_url: str | None = None
    manual: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True)
class ApiDetail:
    connection: McpConnection
    auth: str
    auth_name: str | None
    source: str
    spec_title: str | None
    spec_version: str | None
    operations: list[Any]                # domain/api_tools.Operation
    health: dict[str, Health] = field(default_factory=dict[str, Health])     # işlem adı → son görülen durum


@dataclass(frozen=True)
class ConnectionCheck:
    """"Şimdi denetle"nin sonucu (ARC)."""
    connection: McpConnection
    operations: dict[str, Health] = field(default_factory=dict[str, Health])     # REST: işlem adı → şimdiki durum
    skipped: dict[str, str] = field(default_factory=dict[str, str])      # çağrılmayan işlem → kısa neden kodu
    unfinished: int = 0                  # süre yetmediği için denenmeyen işlem; durumları değişmedi
    measured: bool = True                # False: geçit sonuç bildirmedi, bağlantının durumu değişmedi


@dataclass(frozen=True)
class RuleResult:
    """Adı bırakılan uca bağlı kural ve ona ne olduğu."""
    id: UUID
    name: str
    effect: str
    outcome: RuleOutcome


@dataclass(frozen=True)
class SavedOperation:
    operation: Any                       # domain/api_tools.Operation
    health: Health
    renamed_from: str | None             # eski (ya da eklemede istenen) ad; ad değişmediyse None
    rules: tuple[RuleResult, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RemovedOperation:
    name: str
    rules: tuple[RuleResult, ...]


@dataclass(frozen=True)
class SavedRule:
    rule: ToolRule
    warnings: tuple[str, ...]


# (açık transaction, kiracı) → ConnectionsTables (.mcp, .api_connections, .tool_rules). SQL modülün adaptörlerinde.
ConnectionsTablesFor = Callable[[Any, UUID], Any]

"""connections sözleşmesi (ANAYASA §2, B2; HS): bağlantılar, araç kataloğu, kurum kuralları.

Okuma sözleşmesi `ToolCatalog`: harness'in bağlantıları, araçları ve kurum kurallarını okuduğu tek yol (HS 4a).

M3: kurum kurallarının biçimi + değerlendirmesi (ADR-049; harness çalışma anında) `rules.py`'de, saf; buradan
`X as X` importuyla dışa açık (yeniden dışa aktarım). Argüman örüntüleri evaluation sözleşmesinde (ADR-047).
Kural doğrulaması modülün domain'inde.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.jobs import Job
from hisar_core.processes import PORTAL_APP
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
from modules.connections.contract.rules import ToolRule, Verdict
from modules.connections.contract.rules import applies as applies
from modules.connections.contract.rules import condition_holds as condition_holds
from modules.connections.contract.rules import evaluate as evaluate
from modules.connections.contract.values import (
    ApiSourceKind,
    ConnectionKind,
    ConnectionStatus,
    IdentityMode,
    ProvisionStatus,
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




# --- Okuma sözleşmesi: harness'in araç kataloğu ve kurum kuralları (HS adım 4a) ----------------------------------


@dataclass(frozen=True)
class McpServer:
    """Kiracının onaylı MCP bağlantısı (göç 0014): asistan tanımındaki kısa ad → LiteLLM sunucu adı."""
    slug: str
    name: str
    server_name: str
    write_tools: tuple[str, ...] = ()     # kurumun onaylı yazma için açtığı araçlar (ADR-040)
    context: str | None = None            # kurumun bağlantı bilgisi (site, varsayılan proje…), talimata eklenir
    catalog_slug: str | None = None       # katalog kartı: araç sonucu ipuçları
    identity_mode: IdentityMode = IdentityMode.TENANT
    user_server_name: str | None = None   # karma kipte yazma araçlarının sunucusu (kullanıcı kimliği)
    allowed_groups: tuple[str, ...] = ()  # kullanabilen gruplar (YT3 K9): boş = herkes; dışındakine araç verilmez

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


@dataclass(frozen=True)
class SavedRule:
    rule: ToolRule
    warnings: tuple[str, ...]


# --- LiteLLM takım izni (M3 adım 5): bağlantı değişikliğiyle aynı transaction'da kuyruğa, portal-api'nin DBOS işçisi
# kurumun güncel onaylı bağlantılarından izni yazar (idempotent; kurum başına sıralı, yanıt yoksa yeniden dener).
TEAM_SYNC_APP = PORTAL_APP
TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW = "connections.team", "connections.sync_team"
ON_USER_REMOVED = "connections.on_user_removed"       # platform.user_removed tüketicisi (ADR-072)
# Bağlantı açma saga'sı (DZ3 A3, ANAYASA §5): satırla aynı transaction'da kuyruğa; iş kimliği bağlantı kimliğinden
# (aynı bağlantı iki kez açılmaz), kurum başına sıralı (takım izniyle aynı kuyruk).
PROVISION_WORKFLOW = "connections.provision"


def team_sync_job(tenant_id: UUID, change_id: str) -> Job:
    """`change_id`: değişikliğin kimliği (her değişiklik ayrı iş; hepsi o anki güncel durumu yazar)."""
    return Job(TEAM_SYNC_APP, TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW, f"team-sync:{tenant_id}:{change_id}", (tenant_id,),
               partition=str(tenant_id))


def provision_job(tenant_id: UUID, connection_id: UUID) -> Job:
    return Job(TEAM_SYNC_APP, TEAM_SYNC_QUEUE, PROVISION_WORKFLOW, provision_job_id(connection_id),
               (str(tenant_id), str(connection_id)), partition=str(tenant_id))


def provision_job_id(connection_id: UUID) -> str:
    return f"provision:{connection_id}"


# İş akışı sınıfları (ADR-096): DBOS sınıf adı; üretici istemci iş akışı adını bununla sınıfa ve örneğe çözer
TEAM_CLASS = "connections.team"
PROVISION_CLASS = "connections.provision"
EVENTS_CLASS = "connections.events"
WORKFLOW_CLASSES: Mapping[str, str] = {TEAM_SYNC_WORKFLOW: TEAM_CLASS, PROVISION_WORKFLOW: PROVISION_CLASS,
                                       ON_USER_REMOVED: EVENTS_CLASS}


# (açık transaction, kiracı) → ConnectionsTables (.mcp, .api_connections, .tool_rules). SQL modülün adaptörlerinde.
ConnectionsTablesFor = Callable[[Any, UUID], Any]


class McpConnections(Protocol):
    """MCP bağlantıları (ADR-021): başvuru, araç açma, kimlik, operatör onayı. `approved`: dört göz isteği."""

    def catalog(self) -> list[CatalogServer]: ...

    async def list(self, actor: Any) -> list[McpConnection]: ...

    async def connect(self, actor: Any, *, name: str, catalog_slug: str | None, url: str | None, auth: str,
                      secret: str | None, user_id: UUID | None, context: str | None = None,
                      identity_mode: IdentityMode = IdentityMode.TENANT, oauth_client: dict[str, Any] | None = None,
                      idempotency_key: str | None = None) -> McpConnection:
        """Açılış iş akışını başlatır ve sonucunu bekler; süre dolarsa `provision_status="provisioning"` döner
        (DZ3 A3). `idempotency_key`: aynı anahtar ve istek → aynı bağlantı."""
        ...

    async def tools(self, actor: Any, connection_id: UUID) -> tuple[McpConnection, list[McpTool]]: ...

    async def set_tools(self, actor: Any, connection_id: UUID, tools: list[str], write_tools: list[str] | None = None,
                        approved: Any = None) -> McpConnection: ...

    async def set_context(self, actor: Any, connection_id: UUID, context: str | None) -> McpConnection: ...

    async def update_credentials(self, actor: Any, connection_id: UUID, auth: str | None,
                                 secret: str | None) -> McpConnection: ...

    async def refresh_catalog(self, tenant_id: UUID) -> tuple[int, int]: ...

    async def delete(self, actor: Any, connection_id: UUID) -> None: ...

    async def review(self, tenant_id: UUID, connection_id: UUID, *, approve: bool, actor: str,
                     note: str | None = None) -> McpConnection: ...


class ConnectionAccess(Protocol):
    """Bağlantının kullanır grupları (YT3 K9): yalnızca `connections.manage`; boş = kurumdaki herkes. Grubu dışındaki
    kişinin koşusunda bağlantının araçları ajana verilmez (harness); API anahtarı kanalında gruplu bağlantı kapalı."""

    async def set_access(self, actor: Any, connection_id: UUID, groups: list[str]) -> McpConnection: ...


class McpOAuthLinks(Protocol):
    """Kullanıcı başına OAuth (ADR-072): kullanıcının kendi hesabını bağlantıya bağlaması."""

    async def start(self, actor: Any, connection_id: UUID | None, return_to: str | None,
                    slug: str | None = None) -> str:
        """Yetki adresi (tarayıcı oraya gider)."""
        ...

    async def callback(self, actor: Any, state: str, code: str | None, error: str | None) -> tuple[str, str | None]:
        """(dönülecek portal yolu, hata kodu ya da None)."""
        ...

    async def unlink(self, actor: Any, connection_id: UUID) -> None: ...


class McpUserLinks(Protocol):
    """Kullanıcıların bağlı hesapları (ADR-072, KK3): belirteç görünmez, yalnızca kayıt."""

    async def mine(self, actor: Any) -> list[tuple[McpConnection, datetime | None]]:
        """Bağlı hesaplarım: onaylı kullanıcı / karma kip bağlantılar ve bağlanma zamanı."""
        ...

    async def counts(self, actor: Any) -> dict[UUID, int]: ...

    async def revoke_all(self, actor: Any, connection_id: UUID) -> int: ...


class ApiConnections(Protocol):
    """REST API bağlantıları (ADR-051): önizleme, bağlama, ayrıntı, kimlik, işlem deneme."""

    async def preview(self, actor: Any, source: ApiSource) -> Any: ...    # domain/api_tools.ParseResult

    async def connect(self, actor: Any, *, name: str, base_url: str, auth: str, auth_name: str | None,
                      secret: str | None, source: ApiSource, selected: list[str] | None, kinds: dict[str, str],
                      context: str | None, user_id: UUID | None,
                      idempotency_key: str | None = None) -> McpConnection: ...

    async def detail(self, actor: Any, connection_id: UUID) -> ApiDetail: ...

    async def update_credentials(self, actor: Any, connection_id: UUID, auth: str, auth_name: str | None,
                                 secret: str | None) -> McpConnection: ...

    async def try_operation(self, actor: Any, connection_id: UUID, name: str,
                            arguments: dict[str, Any]) -> tuple[str, bool]: ...


class ToolRules(Protocol):
    """Kurum kuralları (ADR-049); değişiklik dört gözdeyse istek oluşur, `apply_change` onaylananı uygular."""

    async def list(self, actor: Any) -> list[ToolRule]: ...

    async def create(self, actor: Any, rule: ToolRule, approved: Any = None) -> SavedRule: ...

    async def update(self, actor: Any, rule_id: UUID, rule: ToolRule, approved: Any = None) -> SavedRule: ...

    async def delete(self, actor: Any, rule_id: UUID, approved: Any = None) -> None: ...

    async def reorder(self, actor: Any, ids: list[UUID], approved: Any = None) -> list[ToolRule]: ...

    async def apply_change(self, actor: Any, request: Any) -> object: ...

    async def test(self, actor: Any, connection: str, tool: str, arguments: dict[str, Any], assistant: str = "",
                   channel: str = "portal", draft: ToolRule | None = None) -> Verdict: ...


class ToolRuleLookup(Protocol):
    """Aynı işlemde kurum kuralları (ADR-049): harness (görevin `auto` kuralları, OT O3 kapısı)."""

    async def list(self) -> list[ToolRule]: ...


class McpLookup(Protocol):
    """Aynı işlemde kurumun MCP bağlantıları ve katalogları (M6 K3): studio (onaylı bağlantı, yazma araçları, bağımlılık
    uyarısı), conversations (çağrı planı)."""

    async def list(self) -> list[McpConnection]: ...

    async def approved_slugs(self) -> frozenset[str]:
        """Onaylı bağlantıların kısa adları: asistana yalnızca bunlar verilebilir (ADR-021)."""
        ...

    async def catalog(self, connection_id: UUID) -> list[McpTool]: ...

"""connections modülünün dış bağımlılıkları (ANAYASA §4): bağlantı tabloları, LiteLLM MCP geçidi, api-bridge, ad
çözücü. Servisler yalnızca bunları bilir."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.jobs import Jobs
from hisar_core.limits import Limit
from modules.connections.contract import (
    ConnectionKind,
    ConnectionStatus,
    Health,
    IdentityMode,
    McpConnection,
    McpTool,
    ProvisionStatus,
    ToolRule,
)
from modules.connections.domain.api_tools import Operation, Request
from modules.connections.domain.oauth import AuthServer, FlowState, OAuthClient, Tokens
from modules.connections.domain.openapi_spec import ParseResult
from modules.platform.contract import Approvals, AuditLog, Idempotency, TenantAccount
from modules.studio.contract import AssistantSlugs


class McpRepository(Protocol):
    async def list(self) -> list[McpConnection]: ...
    async def get(self, connection_id: UUID) -> McpConnection | None: ...

    async def lock(self, connection_id: UUID) -> McpConnection | None:
        """Satırı işlem sonuna kadar kilitleyip okur: araç açma ile uç düzenleme birbirini bekler."""
        ...

    async def create(self, slug: str, name: str, catalog_slug: str | None, url: str, hosting: str,
                     server_name: str, created_by: UUID | None, context: str | None = None,
                     kind: ConnectionKind = ConnectionKind.MCP, identity_mode: IdentityMode = IdentityMode.TENANT,
                     user_server_name: str | None = None,
                     auth: str | None = None) -> UUID:
        """Açılış durumunda (`provisioning`) satır; LiteLLM kimlikleri açılış iş akışında yazılır (DZ3 A3). Aynı kısa
        ad → AppError(mcp_connection_exists)."""
        ...

    # --- açılış saga'sı (DZ3 A3): kurum kimliğinin sırrı yalnızca açılış süresince şifreli satırda ---
    async def set_provision_secret(self, connection_id: UUID, secret_enc: str) -> None: ...
    async def provision_secret(self, connection_id: UUID) -> tuple[str | None, str | None]:
        """(kimlik türü, şifreli sır)."""
        ...
    async def set_servers(self, connection_id: UUID, server_id: str, user_server_id: str | None) -> None: ...
    async def set_provision_status(self, connection_id: UUID, status: ProvisionStatus) -> None:
        """`ready` / `failed`: şifreli sır da silinir."""
        ...

    async def set_catalog_subject(self, connection_id: UUID, subject: str) -> None: ...
    async def save_oauth_client(self, connection_id: UUID, client: OAuthClient) -> None: ...
    async def oauth_client(self, connection_id: UUID) -> OAuthClient | None: ...
    # kullanıcıların bağlı hesapları (göç 0063, belirteç yok)
    async def link_user(self, connection_id: UUID, subject: str) -> None: ...
    async def unlink_user(self, connection_id: UUID, subject: str) -> None: ...
    async def linked_users(self, connection_id: UUID) -> list[str]: ...
    async def link_counts(self) -> dict[UUID, int]: ...
    async def links_of(self, subject: str) -> dict[UUID, datetime]: ...
    async def unlink_everywhere(self, subject: str) -> None: ...

    async def set_status(self, connection_id: UUID, status: ConnectionStatus, note: str | None) -> None: ...
    async def set_tools(self, connection_id: UUID, tools: tuple[str, ...],
                        write_tools: tuple[str, ...] = ()) -> None: ...
    async def set_context(self, connection_id: UUID, context: str | None) -> None: ...
    async def save_catalog(self, connection_id: UUID, tools: list[McpTool]) -> int: ...
    async def catalog(self, connection_id: UUID) -> list[McpTool]: ...
    async def reset_embeddings(self, connection_id: UUID) -> None:
        """Bağlantı bilgisi değişti: araç metni değişir, ingest-worker yeniden gömer (ADR-048)."""
        ...

    async def catalog_age_h(self, connection_id: UUID) -> float | None:
        """Katalog en son ne zaman listelendi (saat); hiç yoksa None."""
        ...

    async def set_note(self, connection_id: UUID, note: str | None) -> None: ...

    async def set_health(self, connection_id: UUID, health: Health) -> None:
        """Yalnızca sağlık sütunları; `updated_at` değişmez."""
        ...

    async def forget_auth_failure(self, connection_id: UUID) -> None:
        """Kimlik yenilendi: `auth_failed` durumu `unknown` olur (zamanı da silinir), ötekiler kalır."""
        ...

    async def set_allowed_groups(self, connection_id: UUID, groups: tuple[str, ...]) -> None: ...
    async def delete(self, connection_id: UUID) -> None: ...


class ToolRuleRepository(Protocol):
    """Kurum araç kuralları (göç 0042, ADR-049)."""

    async def list(self) -> list[ToolRule]: ...

    async def get(self, rule_id: UUID) -> ToolRule | None: ...

    async def create(self, rule: ToolRule, connection_id: UUID, actor: str) -> UUID: ...

    async def update(self, rule_id: UUID, rule: ToolRule, connection_id: UUID) -> None: ...

    async def delete(self, rule_id: UUID) -> None: ...

    async def reorder(self, ids: list[UUID]) -> None: ...


@dataclass(frozen=True)
class ApiConnectionInfo:
    """REST API bağlantısının ayarı (sır yalnızca var / yok)."""

    connection_id: UUID
    auth: str
    auth_name: str | None
    has_secret: bool
    source: str
    spec_title: str | None
    spec_version: str | None


class ApiConnectionRepository(Protocol):
    """REST API bağlantıları (göç 0044, ADR-051)."""

    async def create(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None,
                     source: str, title: str | None, version: str | None, operations: list[Operation]) -> None: ...

    async def get(self, connection_id: UUID) -> ApiConnectionInfo | None: ...

    async def operations(self, connection_id: UUID) -> list[Operation]: ...

    async def add_operation(self, connection_id: UUID, op: Operation) -> None: ...

    async def replace_operation(self, connection_id: UUID, name: str, op: Operation, *, keep_health: bool) -> None:
        """Sırası korunur; `keep_health` değilse durum `unknown` olur."""
        ...

    async def remove_operation(self, connection_id: UUID, name: str) -> None: ...

    async def retired_names(self, connection_id: UUID) -> tuple[str, ...]: ...

    async def retire_name(self, connection_id: UUID, name: str) -> None:
        """Ad bu bağlantıda bir daha verilmez."""
        ...

    async def operations_health(self, connection_id: UUID) -> dict[str, Health]:
        """İşlem adı → son görülen durum."""
        ...

    async def health_by_connection(self) -> dict[UUID, list[Health]]:
        """Kurumun bütün REST işlemlerinin durumu, bağlantıya göre (uçsuz bağlantı yok)."""
        ...

    async def record_health(self, connection_id: UUID, seen: Operation, health: Health, *, every_s: int) -> bool:
        """Yalnızca sağlık sütunları, tek koşullu yazım: işlem hâlâ `seen`'in adı, yöntemi, yolu, parametreleri ve
        gövdesindeyse; durum değiştiyse ya da son yazım `every_s`'ten eskiyse. Yazıldı mı döner."""
        ...

    async def forget_auth_failure(self, connection_id: UUID) -> None:
        """Kimlik yenilendi: `auth_failed` işlemler `unknown` olur, ötekiler kalır."""
        ...

    async def set_secret(self, connection_id: UUID, auth: str, auth_name: str | None,
                         secret_enc: str | None) -> None: ...


class ConnectionsUnit(Protocol):
    """Kiracı bağlamlı tek transaction: bağlantı tabloları + denetim / onay (platform sözleşmeleri) + kısıtlar.
    Bileşimin kiracı işlemi sağlar (M6 K3). `assistants` studio sözleşmesinden (`AssistantSlugs`: kural
    doğrulamasında asistan adları), `tenants` platformdan (`TenantAccount`: LiteLLM takımı)."""
    @property
    def mcp(self) -> McpRepository: ...
    @property
    def api_connections(self) -> ApiConnectionRepository: ...
    @property
    def tool_rules(self) -> ToolRuleRepository: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def approvals(self) -> Approvals: ...
    @property
    def idempotency(self) -> Idempotency: ...
    @property
    def jobs(self) -> Jobs: ...
    @property
    def tenants(self) -> TenantAccount: ...
    @property
    def assistants(self) -> AssistantSlugs: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


ConnectionsScope = Callable[[UUID], AbstractAsyncContextManager[ConnectionsUnit]]


class RateLimiter(Protocol):
    """`hisar_core.ratelimit.RedisRateLimiter`; Redis yanıt vermezse istisna yükselir."""

    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...


@dataclass(frozen=True)
class ApiCheck:
    """Köprünün denetim özeti: yanıt gövdesi yok, durumlar veritabanında."""
    skipped: dict[str, str]     # çağrılmayan işlem → kısa neden kodu
    unfinished: int             # süre yetmedi, denenmedi


class ApiBridge(Protocol):
    """api-bridge (ADR-051): REST API'yi MCP sunucusu olarak sunan iç servis. LiteLLM'e kaydedilecek adres ve
    bağlantı belirteci; çıkış vekilinden spec indirme ve okuma işlemini deneme."""

    def connection_url(self, tenant_id: UUID, connection_id: UUID) -> str: ...

    def connection_token(self, tenant_id: UUID, connection_id: UUID) -> str: ...

    async def fetch_spec(self, url: str) -> str: ...

    async def try_operation(self, tenant_id: UUID, connection_id: UUID, name: str,
                            arguments: dict[str, Any]) -> tuple[str, bool]: ...

    async def check(self, tenant_id: UUID, connection_id: UUID) -> ApiCheck:
        """Okuyan GET uçlarını kayıtlı örnekleriyle dener, durumlarını yazar."""
        ...


@dataclass(frozen=True)
class GatewayProbe:
    outcome: str                # LiteLLM `server_outcomes` durumu (ok, timeout, internal …)
    latency_ms: int


class McpGateway(Protocol):
    """LiteLLM MCP geçidi (ADR-021), master key ile. Sunucu etkisiz kurulur: izni takım nesnesi verir."""

    async def create_server(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                            description: str) -> None:
        """Sunucu çağıranın verdiği kimlikle kurulur; aynı kimlik zaten varsa başarı (idempotent, DZ3 A3). Geçit
        kaydı reddederse AppError(mcp_server_rejected). Kimlik bilgisi LiteLLM'de saklanır."""
        ...

    async def update_credentials(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                                 description: str) -> None: ...
    async def delete_server(self, server_id: str) -> None:
        """Sunucu yoksa da başarı (404 kabul)."""
        ...

    async def create_oauth_server(self, server_id: str, server_name: str, url: str, client: OAuthClient,
                                  secret: str | None, description: str) -> None:
        """Kullanıcı başına OAuth sunucusu (ADR-072); belirteci geçit saklar ve yeniler. Kimlik ve tekrar
        `create_server` ile aynı kural."""
        ...

    async def store_user_token(self, server_id: str, subject: str, tokens: Tokens) -> None: ...
    async def delete_user_token(self, server_id: str, subject: str) -> None: ...

    async def list_tools_as(self, server_name: str, server_id: str, subject: str) -> list[McpTool]:
        """Kullanıcının kendi belirteciyle araçlar; bağlı değilse AppError(mcp_user_auth_required)."""
        ...

    async def list_tools(self, server_name: str) -> list[McpTool]:
        """Sunucunun araçları (MCP protokol ucu: readOnlyHint korunur). Ulaşılamazsa AppError(mcp_unreachable)."""
        ...

    async def probe(self, server_name: str, timeout_s: float) -> GatewayProbe:
        """Sağlık yoklaması: araç listesi istenir, araç çağrılmaz. Geçit sunucu için sonuç bildirmediyse ya da süre
        dolduysa AppError(mcp_unreachable): sunucunun durumu bilinmiyor."""
        ...

    async def probe_as(self, server_name: str, server_id: str, subject: str, timeout_s: float) -> GatewayProbe:
        """`probe`, kullanıcının kendi belirteciyle; bağlı değilse AppError(mcp_user_auth_required)."""
        ...

    async def set_team_permissions(self, team_id: str, permissions: dict[str, list[str]]) -> None:
        """Takımın görebileceği sunucular ve her birinde çağırabileceği araçlar (tam liste, üzerine yazar)."""
        ...


class OAuthServer(Protocol):
    """Bağlı sistemin yetki sunucusu (ADR-072): keşif, istemci kaydı (DCR), kod değişimi. Dış istekler çıkış
    vekilinden; belirteç dönüşü yalnızca bellekte."""

    async def discover(self, mcp_url: str) -> AuthServer:
        """MCP adresinden yetki sunucusu. Bulunamazsa AppError(mcp_oauth_unsupported)."""
        ...

    async def register(self, server: AuthServer, redirect_uri: str, client_name: str,
                       scopes: tuple[str, ...]) -> tuple[str, str | None]:
        """(istemci kimliği, sır ya da None). DCR yoksa / reddedilirse AppError(mcp_oauth_registration_failed)."""
        ...

    async def exchange(self, client: OAuthClient, secret: str | None, code: str, verifier: str,
                       redirect_uri: str, resource: str | None) -> Tokens: ...


class OAuthFlows(Protocol):
    """Başlat → geri dönüş arası akış durumu (Redis, kısa ömürlü, tek kullanımlık)."""

    async def put(self, state: str, flow: FlowState, ttl_s: int) -> None: ...

    async def pop(self, state: str) -> FlowState | None:
        """Okur ve siler: aynı `state` ikinci kez kullanılamaz."""
        ...


class HostResolver(Protocol):
    async def resolve(self, host: str) -> list[str]:
        """Adın IP adresleri; çözülemezse boş liste."""
        ...


class SpecReader(Protocol):
    def parse(self, text: str) -> ParseResult:
        """OpenAPI / Swagger metni (JSON ya da YAML) → işlemler; okunamazsa `api_spec_invalid` (ADR-051)."""
        ...


# --- api-bridge: müşterinin REST API'si (ADR-051) ----------------------------------------------------------


@dataclass(frozen=True)
class ApiTarget:
    """Bağlantının çağrı bilgisi: kurumun temel adresi ve kimlik (sır çözülmüş, yalnızca bellekte)."""
    base_url: str
    auth: str                   # none | bearer | api_key_header | api_key_query | basic
    auth_name: str | None
    secret: str | None
    active: bool = False        # bağlantı onaylı ve kurulu


@dataclass(frozen=True)
class ApiCall:
    """Tek ucun çağrı bilgisi: bağlantı, açık liste ve uç aynı sorgudan."""
    target: ApiTarget
    operation: Operation
    opened: bool                # uç sınıfının açık listesinde (okuma `enabled_tools`, yazma `write_tools`)


@dataclass(frozen=True)
class ApiResponse:
    status: int
    content_type: str
    body: bytes


class ApiStore(Protocol):
    async def target(self, tenant_id: UUID, connection_id: UUID) -> ApiTarget | None: ...

    async def operations(self, tenant_id: UUID, connection_id: UUID) -> list[Operation]: ...

    async def call(self, tenant_id: UUID, connection_id: UUID, name: str) -> ApiCall | None: ...

    async def record_health(self, tenant_id: UUID, connection_id: UUID, seen: Operation, health: Health, *,
                            every_s: int) -> bool:
        """`ApiConnectionRepository.record_health` ile aynı koşullu yazım."""
        ...


class NoReplyError(AppError):
    """İstek gönderildi, cevap gelmedi: sistem işlemi yapmış olabilir. Kod ve durum gitmeyen istekle aynı."""


class ApiCaller(Protocol):
    async def send(self, request: Request, target: ApiTarget, timeout_s: float, max_bytes: int) -> ApiResponse:
        """Cevap alınamazsa AppError; istek gönderildikten sonraysa `NoReplyError`."""
        ...

    async def fetch(self, url: str, max_bytes: int) -> bytes: ...


# --- Araç kataloğu gömmesi (ADR-048; ingest-worker bağlar) ---------------------------------------------------


class ToolCatalog(Protocol):
    """Araç kataloğu (ADR-048), tek kiracı bağlamında."""

    async def unembedded_tools(self, limit: int) -> list[tuple[UUID, str, str]]:
        """Gömmesi olmayan araçlar (bağlantı, ad, metin)."""
        ...

    async def set_tool_embeddings(self, items: list[tuple[UUID, str, list[float]]]) -> None: ...


class ToolCatalogScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[ToolCatalog]: ...


class ToolEmbedder(Protocol):
    async def embed_tools(self, texts: list[str], tenant_id: UUID) -> list[list[float]]: ...

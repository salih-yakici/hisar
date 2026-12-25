"""connections servis sözleşmeleri: portal ve ops-api router'larının (MCP ve REST API bağlantıları, kişisel hesap
bağlama, kurum araç kuralları) ve aynı işlemde okuyan modüllerin (studio, conversations, harness) çağırdığı
Protocol'ler; uygulama `modules/connections/services`."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol
from uuid import UUID

from modules.connections.contract.rules import ToolRule, Verdict
from modules.connections.contract.values import IdentityMode

if TYPE_CHECKING:                       # veri tipleri __init__'te; o da bu dosyayı dışa aktarır (döngü olmasın)
    from modules.connections.contract import (
        ApiDetail,
        ApiSource,
        CatalogServer,
        ConnectionCheck,
        McpConnection,
        McpTool,
        RemovedOperation,
        SavedOperation,
        SavedRule,
    )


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


class ConnectionHealth(Protocol):
    """"Şimdi denetle" (ARC, `connections.manage`): onaylı bağlantıyı gerçek sistemde dener, durumunu kaydeder."""

    async def check(self, actor: Any, connection_id: UUID) -> ConnectionCheck: ...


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

    async def preview(self, actor: Any, source: ApiSource) -> Any: ...    # domain/openapi_spec.ParseResult

    async def connect(self, actor: Any, *, name: str, base_url: str, auth: str, auth_name: str | None,
                      secret: str | None, source: ApiSource, selected: list[str] | None, kinds: dict[str, str],
                      context: str | None, user_id: UUID | None,
                      idempotency_key: str | None = None) -> McpConnection: ...

    async def detail(self, actor: Any, connection_id: UUID) -> ApiDetail: ...

    async def update_credentials(self, actor: Any, connection_id: UUID, auth: str, auth_name: str | None,
                                 secret: str | None) -> McpConnection: ...

    async def try_operation(self, actor: Any, connection_id: UUID, name: str,
                            arguments: dict[str, Any]) -> tuple[str, bool]: ...


class ApiOperations(Protocol):
    """REST bağlantısının uçlarını sonradan değiştirme (ARC, `connections.manage`): bir ad, bir anlam. `operation`: elle
    ucun form alanları."""

    async def add(self, actor: Any, connection_id: UUID, operation: dict[str, Any],
                  idempotency_key: str | None = None) -> SavedOperation:
        """Kapalı eklenir. İstenen ad kullanılıyorsa ya da bırakılmışsa sunucu ekli ad verir (`renamed_from`). Aynı
        anahtarla gelen tekrar yeni uç açmaz: ilkinin güncel hâli döner."""
        ...

    async def update(self, actor: Any, connection_id: UUID, name: str, operation: dict[str, Any]) -> SavedOperation:
        """Anlamı değişen uç yeni ad alır ve kapanır; eski ad bir daha verilmez."""
        ...

    async def delete(self, actor: Any, connection_id: UUID, name: str) -> RemovedOperation: ...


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

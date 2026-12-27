"""connections sözleşmesinin değer kümeleri (DZ4 adım 5): bağlantının kimlik kipi, türü, onay ve açılış durumu, REST
işleminin sınıfı ve kaynağı. Kimlik kipine bağlı kararlar `IdentityMode`'un özelliklerinde ve `McpConnection`'ın
yöntemlerinde; çağıranlar kipi dizeyle karşılaştırmaz."""
from __future__ import annotations

from enum import StrEnum


class IdentityMode(StrEnum):
    """Bağlantının kimlik kipi (ADR-072): kurumun tek kimliği | her kullanıcı kendi hesabı (OAuth) | okuma kurum,
    yazma kullanıcı kimliğiyle. Kipe bağlı kararlar aşağıdaki özelliklerde; çağıranlar kipi karşılaştırmaz."""
    TENANT = "tenant"
    USER = "user"
    MIXED = "mixed"

    @property
    def links_users(self) -> bool:
        """Kullanıcılar bağlantıya kendi hesabını bağlar (kullanıcı ve karma kip)."""
        return self is not IdentityMode.TENANT

    @property
    def tenant_credentials(self) -> bool:
        """Bağlantıda kurum kimliği var (kurum ve karma kip); kullanıcı kipinde her çağrı kişinin belirteciyle."""
        return self is not IdentityMode.USER

    @property
    def second_server(self) -> bool:
        """Kullanıcı kimlikli ikinci LiteLLM sunucusu var (karma kip: yazma araçları ondan)."""
        return self is IdentityMode.MIXED


class ConnectionKind(StrEnum):
    MCP = "mcp"
    API = "api"          # REST API, köprü üzerinden (ADR-051)


class ConnectionStatus(StrEnum):
    """Bağlantının onay durumu (operatör / otomatik onay, ADR-021)."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProvisionStatus(StrEnum):
    """Açılış saga'sı (DZ3 A3): LiteLLM sunucusu kuruluyor | hazır | kurulamadı; onay durumundan ayrı."""
    PROVISIONING = "provisioning"
    READY = "ready"
    FAILED = "failed"


class OperationKind(StrEnum):
    """REST işleminin sınıfı (ADR-051): tanım sırası daraltma sırasıdır (okuma → yazma → yıkıcı)."""
    READ = "read"
    WRITE = "write"
    DESTRUCTIVE = "destructive"


class ApiSourceKind(StrEnum):
    OPENAPI = "openapi"
    MANUAL = "manual"


class HealthStatus(StrEnum):
    """Bağlantının ya da REST işleminin son görülen durumu (ARC)."""
    UNKNOWN = "unknown"              # henüz denenmedi
    OK = "ok"
    SLOW = "slow"                    # yanıt verdi, `connection_slow_ms`'ten uzun sürdü
    UNREACHABLE = "unreachable"
    AUTH_FAILED = "auth_failed"


class HealthSource(StrEnum):
    """REST işleminin durumunun kaynağı: "Şimdi denetle" | gerçek kullanım."""
    CHECK = "check"
    USE = "use"


class RuleOutcome(StrEnum):
    """Adı bırakılan uca bağlı kurala ne oldu (ARC)."""
    MOVED = "moved"                  # yeni ada taşındı
    DISABLED = "disabled"            # `auto`: kapatıldı
    UNMATCHED = "unmatched"          # olduğu gibi kaldı, artık bir araca uymuyor

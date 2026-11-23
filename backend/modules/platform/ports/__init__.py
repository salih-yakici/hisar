"""platform modülünün dış bağımlılıkları (ANAYASA §4): `core` (kimlik, oturum, tablolar, LiteLLM, e-posta, DNS),
`unit` (kiracı işlemi), `audit` (denetim kaydı) ve `operator` (Keycloak yönetimi, takımlar, kiracılar arası
dizin, onay kilidi, MCP onay kuyruğu)."""
from modules.platform.ports.audit import AuditLog  # noqa: F401
from modules.platform.ports.core import (  # noqa: F401
    ApiKeyGateway,
    BillingRepository,
    ChatKeyStore,
    GuardrailGateway,
    GuardrailRepository,
    HostResolver,
    IdentityProvider,
    IdentityProviders,
    LimitHistory,
    LoginStateStore,
    Notifier,
    RateLimiter,
    SessionStore,
    SsoRepository,
    TenantDirectory,
    TenantRepository,
    TextMasker,
    TxtResolver,
    UsageSource,
    UserRepository,
)
from modules.platform.ports.operator import (  # noqa: F401
    IdentityUsers,
    McpReviewQueue,
    OpsDirectory,
    ProvisioningLock,
    RealmAdmin,
    RealmGroups,
    RealmGroupSync,
    RealmRoles,
    SsoIdentityAdmin,
    TeamAdmin,
    TenantRealms,
)
from modules.platform.ports.unit import PlatformScope, PlatformUnit  # noqa: F401

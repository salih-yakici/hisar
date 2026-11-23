"""platform modülünün dış bağımlılıkları (ANAYASA §4): kimlik sağlayıcı (Keycloak), oturum ve giriş durumu (Redis),
LiteLLM yönetimi / kullanım / koruma, e-posta, DNS, kendi tabloları ve kiracı işlemi. Servisler yalnızca bunları
bilir."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.jobs import Events, Jobs
from hisar_core.limits import Limit, LimitsService
from hisar_core.permissions import Perm
from hisar_core.resource_access import GroupReferences
from modules.conversations.contract import QuestionSettings
from modules.platform.contract import (
    Approvals,
    DayUsage,
    DirectoryEntry,
    GuardrailSettings,
    Idempotency,
    Metrics,
    Tenant,
    TenantStatus,
    User,
)
from modules.platform.domain.api_key import ApiKey, VerifiedKey
from modules.platform.domain.billing import Billing
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims, SessionToken
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import SsoConfig, SsoDraft
from modules.platform.ports.audit import AuditLog
from modules.studio.contract import AssistantLookup, GeneralAssistantLookup


class IdentityProvider(Protocol):
    def authorization_url(self, login: LoginState, register: bool, lang: str = "tr",  # noqa: FBT001 DZ2 taban (ADR-094)
                          login_hint: str | None = None, idp_hint: str | None = None) -> str:
        """lang: giriş sayfasının dili (portalda seçilen; ADR-023); login_hint: kurum bulma adımındaki e-posta;
        idp_hint: kurumun SSO sağlayıcısı (Keycloak doğrudan ona yönlendirir; YT1)."""
        ...

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims: ...  # ID token doğrulanır

    def logout_url(self, id_token_hint: str | None) -> str: ...

    async def verify_logout_token(self, token: str) -> LogoutClaims: ...  # arka kanal çıkışı; geçersizse AppError

    async def session_token(self, refresh_token: str) -> SessionToken: ...   # SG F2 §10; bitmiş oturum 401


class IdentityProviders(Protocol):
    """Realm başına kimlik sağlayıcı (YT1, ADR-092): başvuru realm'i + kurum realm'leri."""

    base_realm: str

    def for_realm(self, realm: str) -> IdentityProvider:
        """İzinli realm (başvuru realm'i ya da `t-<kısa ad>`); değilse AppError."""
        ...

    def realm_of_token(self, token: str) -> str:
        """İmzası henüz doğrulanmamış belirtecin `iss`'inden izinli realm; değilse AppError."""
        ...

    def realm_of_slug(self, slug: str) -> str: ...      # kurumun realm adı (`t-<kısa ad>`)

    def token_expiry(self, token: str) -> int: ...      # kendi aldığımız belirtecin `exp`'i (imzasız okuma; yoksa 0)


class SessionStore(Protocol):
    async def create(self, data: SessionData) -> str: ...

    async def get(self, session_id: str) -> SessionData | None:
        """Boşta kalma veya mutlak süre dolmuşsa None (ve silinir)."""
        ...

    async def delete(self, session_id: str) -> None: ...

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> list[SessionData]:
        """Keycloak oturumuna veya kullanıcıya bağlı tüm portal oturumlarını siler (Z2); silinenleri döner (Y11)."""
        ...

    # Kurum belirteci (SG F2): yenilenen yenileme belirteci ve oturuma bağlı belirteç önbelleği
    async def refreshed(self, session_id: str, data: SessionData) -> None: ...   # yenileme belirteci + izinler

    async def org_token(self, session_id: str) -> str | None: ...

    async def put_org_token(self, session_id: str, token: str, ttl_s: int) -> None: ...

    async def put_renewal(self, secret: str, session_id: str, ttl_s: int) -> bool: ...   # uzun iş: biletle yenileme
    async def renewal_session(self, secret: str) -> str | None: ...


class LoginStateStore(Protocol):
    async def put(self, login: LoginState) -> None: ...

    async def pop(self, state: str) -> LoginState | None:
        """Tek kullanımlık: okunan durum silinir (tekrar saldırısı yok)."""
        ...


class RateLimiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...

    async def used(self, bucket: str) -> int:
        """Penceredeki sayaç, artırmadan."""
        ...


class TenantDirectory(Protocol):
    """Kiracılar arası tek değer soruları — RLS dışı, dar fonksiyonlar (ADR-014)."""

    async def by_org_alias(self, alias: str) -> DirectoryEntry | None: ...

    async def tenant_for_subject(self, subject: str) -> DirectoryEntry | None:
        """Kullanıcının üye olduğu onaylanmış kiracı (ADR-015); başvurular dahil değil."""
        ...
    async def realm_slug_for_email(self, email: str) -> str | None:
        """Girişte kurum bulma (YT1): kayıtlı kullanıcının ya da doğrulanmış SSO alan adının kurumu (kısa ad)."""
        ...

    async def sso_slug_for_email(self, email: str) -> str | None:
        """E-posta alan adı canlı SSO alan adıysa o kurumun kısa adı (giriş doğrudan sağlayıcıya; YT1)."""
        ...

    async def signup_for_subject(self, subject: str) -> DirectoryEntry | None:
        """Kullanıcının son başvurusu, durumu ne olursa olsun."""
        ...
    async def active_count(self) -> int: ...

    async def tenant_ids(self) -> list[UUID]:
        """Verisi olabilecek kiracılar (yalnızca kimlik; tarama her kiracının kendi RLS bağlamında)."""
        ...


class UserRepository(Protocol):
    async def get_by_subject(self, subject: str) -> User | None: ...

    async def get(self, user_id: UUID) -> User | None: ...
    async def list(self) -> list[User]: ...

    async def create(self, subject: str, email: str, role: Role, groups: tuple[str, ...] = ()) -> User:
        """E-posta bu kiracıda varsa AppError(user_exists); kişi başka kiracıdaysa user_in_other_tenant."""
        ...

    async def update(self, user_id: UUID, role: Role, groups: tuple[str, ...]) -> User: ...
    async def delete(self, user_id: UUID) -> None: ...
    async def set_subject(self, user_id: UUID, subject: str) -> None: ...
    async def with_role(self, role: Role) -> list[User]: ...
    async def with_permission(self, permission: Perm) -> list[User]: ...
    async def set_permissions(self, user_id: UUID, permissions: frozenset[str]) -> None:
        """Etkin izinleri yazar (genişletilmiş saklanır; kaynak Keycloak)."""
        ...

    async def lock_owners(self) -> int:
        """Owner satırlarını işlem sonuna dek kilitler, sayıyı döner (son owner yarışı, Y4)."""
        ...

    async def touch_login(self, subject: str, email: str, permissions: frozenset[str],
                          groups: tuple[str, ...] | None = None) -> User | None:
        """Giriş anı, belirteçteki izinler ve gruplar (izdüşüm, YT2 K1; None → gruplar kalır); satır açmaz."""
        ...


class TenantRepository(Protocol):
    async def get(self) -> Tenant | None: ...

    async def create(self, name: str, slug: str, requested_by: str, requester_email: str | None = None) -> Tenant:
        """Kapsamın tenant_id'siyle; slug çakışırsa slug_taken, açık başvuru varsa signup_pending."""
        ...

    async def transition(self, allowed_from: set[TenantStatus], to: TenantStatus) -> bool:
        """Koşullu durum geçişi; mevcut durum izinli değilse False (yarış yok)."""
        ...

    async def release_slug(self) -> None:
        """Reddedilen başvurunun kısa adını serbest bırakır (Z10)."""
        ...
    async def set_litellm_team(self, team_id: str) -> None: ...
    async def litellm_team(self) -> str | None: ...

    async def timezone(self) -> str:
        """Kurumun saat dilimi; ayarlanmamışsa kurulum varsayılanı (TenantAccount ile aynı)."""
        ...

    async def set_timezone(self, name: str | None) -> None:
        """None: kurulum varsayılanına döner."""
        ...


class GuardrailRepository(Protocol):
    async def get(self) -> tuple[GuardrailSettings, datetime | None] | None: ...

    async def save(self, settings: GuardrailSettings, pack_version: int, updated_by: UUID | None) -> datetime:
        """Ayarları yazar, `applied_at` = şimdi (çağıran LiteLLM'e uyguladıktan sonra)."""
        ...


class HostResolver(Protocol):
    async def resolve(self, host: str) -> list[str]:
        """Adın IP adresleri; çözülemezse boş liste."""
        ...


class GuardrailGateway(Protocol):
    """LiteLLM koruyucuları (ADR-019): kiracı başına, ad ekine göre (içerik filtresi "", sağlama "-sagla")
    koruyucu + politika + takım bağı. Yeniden uygulanabilir. Parametre None → o koruyucu bağı ve politikasıyla
    silinir (KR: geçidin geri çağrı sınırı)."""

    async def apply(self, tenant_id: UUID, team_alias: str, guardrails: dict[str, dict | None]) -> None:
        """Takım adı benzersiz değil: bağdan önce adın tek ve bu kiracının takımı olduğu doğrulanır;
        değilse AppError(guardrail_conflict). Ulaşılamazsa AppError(guardrail_unavailable). Uygulanan koruyucu
        geçidin belleğine yüklenmediyse AppError(guardrail_not_loaded): istek korumasız geçerdi."""
        ...

    async def tenants(self) -> set[UUID]:
        """Geçitte koruyucusu kayıtlı kiracılar."""
        ...

    async def missing(self, tenant_id: UUID, suffixes: list[str]) -> list[str]:
        """Verilen eklerden geçidin belleğinde yüklü olmayanlar."""
        ...

    async def remove(self, tenant_id: UUID) -> None:
        """Kiracının bütün koruyucuları, politikaları ve bağları."""
        ...


class ChatKeyStore(Protocol):
    """Portal sohbet anahtarlarının kısa ömürlü deposu (Redis). Ham anahtar yalnızca burada.
    Anahtar (kiracı, kullanıcı, grup kümesi) başına: gruplar anahtarın metadata'sındadır."""

    async def get(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> str | None: ...

    async def put(self, tenant_id: UUID, subject: str, groups: tuple[str, ...], key_id: str, secret: str,
                  ttl_s: int) -> str | None:
        """Kaydeder; aynı (kullanıcı, gruplar) için bir önceki anahtar kimliğini (varsa) döner — silinsin diye."""
        ...

    async def drop(self, tenant_id: UUID, subject: str, groups: tuple[str, ...]) -> None: ...


class UsageSource(Protocol):
    """LiteLLM günlük kullanımı (ADR-018). Her çağrı tek takıma / kurumun kendi etiketlerine süzülü."""

    async def team_days(self, team_id: str, start: date, end: date) -> list[DayUsage]: ...

    async def tag_totals(self, tags: list[str], start: date, end: date) -> dict[str, Metrics]: ...

    async def tag_days(self, tag: str, start: date, end: date) -> list[DayUsage]: ...


class BillingRepository(Protocol):
    """Kurum fiyatı (ADR-030): okuma; yazma yalnızca operatör (OpsDirectory.set_billing)."""

    async def get(self) -> Billing: ...


class SsoRepository(Protocol):
    """Kurum SSO'su (ADR-034): tek satır; sır yalnızca `secret()` ile okunur, onay/retle silinir."""

    async def get(self, *, lock: bool = False) -> SsoConfig | None: ...

    async def save_draft(self, draft: SsoDraft) -> SsoConfig: ...

    async def mark_verified(self) -> None: ...

    async def submit(self, actor: str) -> None: ...

    async def review(self, approved: bool, actor: str, note: str | None) -> None: ...  # noqa: FBT001 DZ2 taban (ADR-094)

    async def unlink(self, actor: str, note: str) -> None: ...

    async def secret(self) -> str | None: ...

    async def legacy_group_map(self) -> dict[str, str]: ...   # geçiş (ANAYASA §15.30): YT2 öncesi SSO eşlemesi

    async def clear_legacy_group_map(self) -> None: ...

    async def set_enabled(self, enabled: bool) -> None: ...  # noqa: FBT001 DZ2 taban (ADR-094)

    async def delete(self) -> None: ...


class TxtResolver(Protocol):
    async def txt(self, name: str) -> list[str]:
        """TXT değerleri; çözülemezse boş liste."""
        ...


class LimitHistory(Protocol):
    async def recent(self, limit: int) -> list[dict]:
        """audit_log `limit.changed`: {key, detail{old, new, by, reason, reset?}, created_at}."""
        ...


class ApiKeyGateway(Protocol):
    """LiteLLM sanal anahtarları (portal-api web, master key). Tek doğruluk kaynağı LiteLLM (ADR-003)."""

    async def list_keys(self, team_id: str) -> list[ApiKey]: ...
    async def get_key(self, key_id: str) -> ApiKey | None: ...

    async def create_key(self, team_id: str, tenant_id: UUID, slug: str, name: str,
                         max_budget: float | None, rpm_limit: int | None) -> tuple[ApiKey, str]:
        """(anahtar, ham_anahtar). Ham anahtar yalnızca bu dönüşte vardır."""
        ...

    async def delete_key(self, key_id: str) -> None: ...

    async def create_chat_key(self, team_id: str, tenant_id: UUID, slug: str, groups: tuple[str, ...],
                              ttl_s: int, user: str | None = None, manager: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                              task_id: UUID | None = None, task_level: int = 0, tpm_limit: int = 0,
                              max_budget: float | None = None) -> tuple[str, str]:
        """(anahtar kimliği, ham anahtar). metadata.purpose = portal-chat; `task_id` verilirse task (OT O1);
        `tpm_limit` / `max_budget` LiteLLM'in kendi anahtar sınırları (görev bütçesi, OT O4; 0 / None = yok)."""
        ...

    async def verify_secret(self, secret: str) -> VerifiedKey | None:
        """Ham anahtarın kaydı (master key ile /key/info); yoksa None."""
        ...

    async def create_embed_key(self, team_id: str, tenant_id: UUID, slug: str, assistant_slug: str,
                               groups: tuple[str, ...], restricted: bool, ttl_s: int) -> tuple[str, str]:  # noqa: FBT001 DZ2 taban (ADR-094)
        """Gömme anahtarı: metadata.purpose = embed, yalnızca bu asistan (agent-service zorlar)."""
        ...


    async def team_spend(self, team_id: str) -> float:
        """Bu takvim ayının takım harcaması, LİSTE biriminde (bütçe dönemi, ADR-030)."""
        ...


class TextMasker(Protocol):
    """Kurumun koruma kuralları + desen paketi, MASKE kipinde (`GuardrailStorageMasker`): görev sonucu e-postası (TB3)
    gibi platformdan çıkan metin için. (metin, en çok karakter) → maskeli metin."""

    async def for_tenant(self, uow: Any) -> Callable[[str, int], str]: ...


class Notifier(Protocol):
    async def tenant_approved(self, email: str, tenant_name: str) -> None: ...

    async def change_requested(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                               requester: str) -> None:
        """Dört göz (ADR-052): diğer yöneticilere onay isteği; içerik yok, bağlantı portala."""
        ...

    async def change_decided(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                             approved: bool, note: str | None) -> None: ...  # noqa: FBT001 DZ2 taban (ADR-094)

    async def restore_notice(self, to: str, tenant_name: str, assistant_name: str, version: int) -> None:
        """Dört göz açıkken acil geri dönüş (onaysız) bildirimi."""
        ...

    async def task_notice(self, to: str, tenant_name: str, task_id: str, kind: str) -> None:
        """Otonom görev (OT): `paused` | `completed` | `failed` | `awaiting` (onay). İçerik yok; portala bağlantı."""
        ...

    async def task_digest(self, to: str, tenant_name: str, writes: int, failed: int, lowered: int) -> None:
        """Haftalık otonom görev özeti (OT O4): yalnızca sayılar; portala bağlantı."""
        ...

    async def task_result(self, to: str, tenant_name: str, task_id: str, task_name: str, text: str,
                          truncated: bool) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        """TB3: tamamlanan görev koşusunun cevabı — kurumun koruma kurallarıyla MASKELİ metin; ek yok, bağlantı var."""
        ...

    async def signup_received(self, to: str, tenant_name: str, slug: str, requester_domain: str) -> None:
        """Operatöre yeni başvuru bildirimi (yalnızca alan adı; tam adres konsolda)."""
        ...


class PlatformUnit(Protocol):
    """Kiracı bağlamlı tek transaction: platform tabloları + denetim / onay / idempotency / iş kuyruğu + kısıtlar.
    Bileşimin kiracı işlemi sağlar (M6 K3). Kurum özetinin okuduğu diğer modül verisi dar sözleşmelerle."""
    users: UserRepository
    tenants: TenantRepository
    audit: AuditLog
    guardrails: GuardrailRepository
    billing: BillingRepository
    sso: SsoRepository
    limits: LimitsService
    limit_history: LimitHistory
    approvals: Approvals
    idempotency: Idempotency
    jobs: Jobs
    events: Events
    assistants: AssistantLookup
    group_references: Sequence[GroupReferences]     # YT3 K6: grup silmede sayım / temizlik (RESOURCES sahipleri)
    general_assistant: GeneralAssistantLookup
    questions: QuestionSettings

    async def effective_limits(self) -> Mapping[Limit, int]: ...


PlatformScope = Callable[[UUID], AbstractAsyncContextManager[PlatformUnit]]

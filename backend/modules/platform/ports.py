"""platform modülünün dış bağımlılıkları (ANAYASA §4): kimlik sağlayıcı (Keycloak), oturum ve giriş durumu (Redis),
LiteLLM yönetimi / kullanım / koruma, e-posta, DNS, kendi tabloları ve kiracı işlemi. Servisler yalnızca bunları
bilir."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from hisar_core.identity import Role
from hisar_core.jobs import Events, Jobs
from hisar_core.limits import Limit, LimitsService
from modules.conversations.contract import QuestionSettings
from modules.platform.contract import (
    Approvals,
    DayUsage,
    DirectoryEntry,
    Idempotency,
    Metrics,
    Tenant,
    TenantStatus,
    User,
)
from modules.platform.domain.api_key import ApiKey, VerifiedKey
from modules.platform.domain.billing import Billing
from modules.platform.domain.guardrails import GuardrailSettings
from modules.platform.domain.login import IdentityClaims, LoginState, LogoutClaims
from modules.platform.domain.session import SessionData
from modules.platform.domain.sso import SsoConfig, SsoDraft
from modules.studio.contract import AssistantLookup, GeneralAssistantLookup


class IdentityProvider(Protocol):
    def authorization_url(self, login: LoginState, register: bool, lang: str = "tr") -> str:
        """lang: giriş sayfasının dili (portalda seçilen; ADR-023)."""
        ...

    async def exchange_code(self, code: str, login: LoginState) -> IdentityClaims:
        """Kodu token'a çevirir, ID token'ı (imza, iss, aud, exp, nonce) doğrular."""
        ...

    def logout_url(self, id_token_hint: str | None) -> str: ...

    async def verify_logout_token(self, token: str) -> LogoutClaims:
        """Arka kanal çıkış token'ı: imza, iss, aud, iat, events, nonce YOK. Geçersizse AppError."""
        ...


class SessionStore(Protocol):
    async def create(self, data: SessionData) -> str: ...

    async def get(self, session_id: str) -> SessionData | None:
        """Boşta kalma veya mutlak süre dolmuşsa None (ve silinir)."""
        ...

    async def delete(self, session_id: str) -> None: ...

    async def revoke(self, *, idp_session_id: str | None = None, subject: str | None = None) -> int:
        """Keycloak oturumuna veya kullanıcıya bağlı tüm portal oturumlarını siler (Z2)."""
        ...


class LoginStateStore(Protocol):
    async def put(self, login: LoginState) -> None: ...

    async def pop(self, state: str) -> LoginState | None:
        """Tek kullanımlık: okunan durum silinir (tekrar saldırısı yok)."""
        ...


class RateLimiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...


class TenantDirectory(Protocol):
    """Kiracılar arası tek değer soruları — RLS dışı, dar fonksiyonlar (ADR-014)."""

    async def by_org_alias(self, alias: str) -> DirectoryEntry | None: ...

    async def tenant_for_subject(self, subject: str) -> DirectoryEntry | None:
        """Kullanıcının üye olduğu onaylanmış kiracı (ADR-015); başvurular dahil değil."""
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
    async def with_role(self, role: Role) -> list[User]: ...

    async def lock_owners(self) -> int:
        """Owner satırlarını işlem sonuna dek kilitler, sayıyı döner (son owner yarışı, Y4)."""
        ...

    async def touch_login(self, subject: str, email: str) -> User | None:
        """Giriş anını yazar. Satır yoksa OLUŞTURMAZ: üyelik yalnızca davetle (ADR-015)."""
        ...


class TenantRepository(Protocol):
    async def get(self) -> Tenant | None: ...

    async def create(self, name: str, slug: str, requested_by: str, requester_email: str | None = None) -> Tenant:
        """Kapsamın tenant_id'siyle; slug çakışırsa slug_taken, açık başvuru varsa signup_pending."""
        ...

    async def transition(self, allowed_from: set[TenantStatus], to: TenantStatus) -> bool:
        """Koşullu durum geçişi; mevcut durum izinli değilse False (yarış yok)."""
        ...

    async def set_idp_org(self, org_id: str) -> None: ...
    async def release_slug(self) -> None:
        """Reddedilen başvurunun kısa adını serbest bırakır (Z10)."""
        ...
    async def set_litellm_team(self, team_id: str) -> None: ...
    async def litellm_team(self) -> str | None: ...


class AuditLog(Protocol):
    """audit_log yalnızca ekleme (docs/02)."""

    async def append(self, action: str, resource: str | None = None, detail: dict[str, Any] | None = None,
                     actor_type: str = "system", user_id: UUID | None = None) -> None: ...

    async def recent(self, limit: int, exclude_prefixes: tuple[str, ...] = ()) -> list[tuple[str, datetime]]: ...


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
    koruyucu + politika + takım bağı. Yeniden uygulanabilir. Parametre None → o koruyucunun bağı kalkar."""

    async def apply(self, tenant_id: UUID, team_alias: str, guardrails: dict[str, dict | None]) -> None:
        """Takım adı benzersiz değil: bağdan önce adın tek ve bu kiracının takımı olduğu doğrulanır;
        değilse AppError(guardrail_conflict). Ulaşılamazsa AppError(guardrail_unavailable)."""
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

    async def review(self, approved: bool, actor: str, note: str | None) -> None: ...

    async def unlink(self, actor: str, note: str) -> None: ...

    async def secret(self) -> str | None: ...

    async def set_group_map(self, group_map: dict[str, str]) -> None: ...

    async def set_enabled(self, enabled: bool) -> None: ...

    async def delete(self) -> None: ...


class TxtResolver(Protocol):
    async def txt(self, name: str) -> list[str]:
        """TXT değerleri; çözülemezse boş liste."""
        ...


class LimitHistory(Protocol):
    async def recent(self, limit: int) -> list[dict]:
        """audit_log `limit.changed`: {key, detail{old, new, by, reason, reset?}, created_at}."""
        ...


class OrganizationAdmin(Protocol):
    """Keycloak Organizations — hepsi idempotent (saga adımları, ANAYASA §5)."""

    async def ensure_org(self, alias: str, name: str) -> str:
        """Kısa adla bulur, yoksa oluşturur; organizasyon id'sini döner."""
        ...

    async def ensure_member(self, org_id: str, user_id: str) -> None: ...


class SsoIdentityAdmin(Protocol):
    """Kurum kimlik sağlayıcısı Keycloak'ta (ADR-034) — yalnızca ops-api; hepsi idempotent."""

    async def import_idp_config(self, protocol: str, metadata_url: str) -> dict[str, str]:
        """Keycloak meta veri adresini okur, sağlayıcı ayarını döner; okunamazsa AppError."""
        ...

    async def ensure_idp(self, org_alias: str, representation: dict, mappers: list[dict], domain: str) -> None:
        """Sağlayıcıyı kurar ya da günceller, eşleyicileri yeniler, organizasyona bağlar, alanı doğrulanmış ekler."""
        ...

    async def remove_idp(self, org_alias: str, idp_alias: str, domain: str) -> None: ...


class TeamAdmin(Protocol):
    """LiteLLM takımları (operatör). Takım adı benzersiz değil: metadata.tenant_id ile aranır."""

    async def ensure_team(self, tenant_id: UUID, slug: str) -> str: ...

    async def suspend_team(self, team_id: str) -> int:
        """Takımın her anahtarını engeller (anında, ölçüldü) + takımı engeller. Engellenen sayısı."""
        ...

    async def reactivate_team(self, team_id: str) -> int: ...


    async def set_team_budget(self, team_id: str, max_budget: float | None) -> None:
        """Aylık takım bütçesi LİSTE biriminde (kurum bütçesi / çarpan); None = sınırsız (ADR-030)."""
        ...

    async def set_team_rate(self, team_id: str, tpm: int, rpm: int) -> None:
        """Takım hız sınırı (kısıtlar team_tpm / team_rpm); 0 = sınırsız."""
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
                              ttl_s: int, user: str | None = None) -> tuple[str, str]:
        """(anahtar kimliği, ham anahtar). metadata.purpose = portal-chat."""
        ...

    async def verify_secret(self, secret: str) -> VerifiedKey | None:
        """Ham anahtarın kaydı (master key ile /key/info); yoksa None."""
        ...

    async def create_embed_key(self, team_id: str, tenant_id: UUID, slug: str, assistant_slug: str,
                               groups: tuple[str, ...], restricted: bool, ttl_s: int) -> tuple[str, str]:
        """Gömme anahtarı: metadata.purpose = embed, yalnızca bu asistan (agent-service zorlar)."""
        ...


    async def team_spend(self, team_id: str) -> float:
        """Bu takvim ayının takım harcaması, LİSTE biriminde (bütçe dönemi, ADR-030)."""
        ...


class Notifier(Protocol):
    async def tenant_approved(self, email: str, tenant_name: str) -> None: ...

    async def change_requested(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                               requester: str) -> None:
        """Dört göz (ADR-052): diğer yöneticilere onay isteği; içerik yok, bağlantı portala."""
        ...

    async def change_decided(self, to: str, tenant_name: str, kind_label: str, target_label: str,
                             approved: bool, note: str | None) -> None: ...

    async def restore_notice(self, to: str, tenant_name: str, assistant_name: str, version: int) -> None:
        """Dört göz açıkken acil geri dönüş (onaysız) bildirimi."""
        ...

    async def signup_received(self, to: str, tenant_name: str, slug: str, requester_domain: str) -> None:
        """Operatöre yeni başvuru bildirimi (yalnızca alan adı; tam adres konsolda)."""
        ...


class ProvisioningLock(Protocol):
    """Onayları sıralar (ADR-014 madde 7). Kilit alınamazsa AppError(provisioning_in_progress)."""

    def __call__(self) -> AbstractAsyncContextManager[None]: ...


class OpsDirectory(Protocol):
    """Operatör aracı: kiracılar arası listeleme, hisar_ops ile (uygulama rolüne verilmez)."""

    async def list(self, status: TenantStatus | None = None) -> list[dict]: ...

    async def stats(self) -> list[dict]:
        """Kurum başına SAYILAR + LiteLLM takımı + fiyat (göç 0017/0018); içerik yok."""
        ...

    async def set_billing(self, tenant_id: UUID, billing: Billing, actor: str) -> None:
        """set_tenant_billing() (göç 0018): yalnızca hisar_ops; denetim kaydı aynı işlemde."""
        ...

    async def assistant_health(self, since: datetime) -> list[dict]:
        """assistant_ops_health() (göç 0023, 0027): kurum + asistan başına yalnızca sayılar (ADR-032, ADR-036)."""
        ...

    async def sso_queue(self) -> list[dict]:
        """tenant_sso_queue() (göç 0025): bekleyen ve canlı SSO bağlantıları; sır yok."""
        ...


class IdentityUsers(Protocol):
    """Keycloak kullanıcıları — yalnızca manage-users (hisar-users istemcisi, ADR-015)."""

    async def ensure_user(self, email: str) -> tuple[str, bool]:
        """E-postayla bulur, yoksa oluşturur. (keycloak_id, kurulum_e-postası_gereksin_mi).
        Doğrulanmamış var olan hesap sıfırlanır ve gerçek sahibine devredilir (security Y1)."""
        ...

    async def send_setup_email(self, user_id: str) -> None:
        """Parola belirleme + e-posta doğrulama bağlantısı (Keycloak e-postası)."""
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
    general_assistant: GeneralAssistantLookup
    questions: QuestionSettings

    async def effective_limits(self) -> Mapping[Limit, int]: ...


PlatformScope = Callable[[UUID], AbstractAsyncContextManager[PlatformUnit]]

"""portal-api'nin dış dünyaya bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime
from typing import Any, BinaryIO, Protocol
from uuid import UUID

from hisar_core.assistants import Definition
from hisar_core.identity import Role
from hisar_core.jobs import Events, Job, Jobs, Subscription
from hisar_core.limits import Limit, LimitsService
from modules.knowledge.contract import CollectionDeleted
from modules.platform.contract import (  # noqa: F401 — bildirim işi platform sözleşmesinde (HS)
    NOTIFY_QUEUE,
    NOTIFY_WORKFLOW,
    Approvals,
    Notice,
    notify_job,
)
from modules.studio.contract import AssistantDeleted
from portal_api.domain.agent_settings import AgentSettings
from portal_api.domain.api_key import ApiKey, VerifiedKey
from portal_api.domain.assistant import Assistant
from portal_api.domain.attachment import Attachment
from portal_api.domain.billing import Billing
from portal_api.domain.chat import ChatAnswer, ChatEvent, ChatMessage
from portal_api.domain.collection import Collection, Document, DocumentSection
from portal_api.domain.conversation import Conversation, StoredMessage, Target
from portal_api.domain.embed import EmbedSession, EmbedSettings
from portal_api.domain.evaluation import CaseResult, EvalCase, EvalRun, Passage, RunActor, RunStatus
from portal_api.domain.feedback import Candidate, Feedback, FeedbackInput, Satisfaction
from portal_api.domain.general_assistant import GeneralAssistantSettings
from portal_api.domain.generated_file import GeneratedFile
from portal_api.domain.guardrails import GuardrailSettings
from portal_api.domain.login import IdentityClaims, LoginState, LogoutClaims
from portal_api.domain.mcp import McpConnection, McpTool
from portal_api.domain.pricing import PriceChange
from portal_api.domain.publish import AssistantVersion, LastEval, PublishRules
from portal_api.domain.search import SearchHit
from portal_api.domain.session import SessionData
from portal_api.domain.skill import SkillContent, SkillUsage, SkillVersion, TenantSkill
from portal_api.domain.sso import SsoConfig, SsoDraft
from portal_api.domain.tenant import DirectoryEntry, Tenant, TenantStatus, User
from portal_api.domain.usage import DayUsage, Metrics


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


class IdempotencyStore(Protocol):
    """Önce ayır, dış çağrıyı yap, sonra yanıtı yaz (docs/02 › Idempotency)."""

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict | None:
        """Yeni ise None (ayrıldı). Tamamlanmışsa saklı yanıt. Gövde farklıysa
        AppError(idempotency_key_reused); ilk istek sürüyorsa AppError(idempotency_in_progress)."""
        ...

    async def complete(self, scope: str, key: str, response: dict) -> None: ...
    async def release(self, scope: str, key: str) -> None: ...

    async def purge_expired(self) -> int:
        """Süresi dolmuş anahtarları siler; silinen sayısı."""
        ...


class CollectionRepository(Protocol):
    async def ids(self) -> set[UUID]: ...

    async def list(self) -> list[Collection]: ...
    async def get(self, collection_id: UUID) -> Collection | None: ...
    async def count(self) -> int: ...

    async def create(self, name: str, description: str | None, groups: tuple[str, ...]) -> UUID:
        """Ad kiracıda alınmışsa AppError(collection_name_taken)."""
        ...

    async def update(self, collection_id: UUID, name: str, description: str | None, groups: tuple[str, ...]) -> None:
        """Gruplar parçaların acl_groups kopyasına da aynı işlemde yazılır."""
        ...

    async def delete(self, collection_id: UUID) -> None: ...


class DocumentRepository(Protocol):
    async def list(self, collection_id: UUID) -> list[Document]: ...
    async def get(self, document_id: UUID) -> Document | None: ...
    async def get_by_filename(self, collection_id: UUID, filename: str, *, lock: bool = False) -> Document | None: ...
    async def count_in_collection(self, collection_id: UUID) -> int: ...

    async def create(self, document_id: UUID, collection_id: UUID, filename: str, mime_type: str, object_key: str,
                     size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None: ...

    async def new_version(self, document_id: UUID, expected_version: int, mime_type: str, object_key: str,
                          size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None:
        """Sürüm beklenenden farklıysa AppError(document_conflict)."""
        ...

    async def delete(self, document_id: UUID) -> None: ...

    async def sections(self, document_id: UUID, groups: tuple[str, ...] | None,
                       limit: int) -> list[DocumentSection]:
        """Aramadaki (etkin) parçalar sırayla. groups None → grup süzmesi yok (yönetici); en çok `limit`."""
        ...


class ObjectStore(Protocol):
    """Ham dosyalar (nesne deposu, RustFS; veri binadan çıkmaz). Anahtarlar hisar_core.documents.keys'ten."""

    async def put(self, key: str, file: BinaryIO, size: int, content_type: str) -> None: ...

    async def delete_prefix(self, prefix: str) -> int:
        """Önekin altındaki tüm nesneleri siler; silinen sayısı. İdempotent."""
        ...


class IngestQueue(Protocol):
    """İndeksleme kuyruğunun okuma tarafı. İş `uow.jobs` ile doküman satırıyla aynı transaction'da kuyruğa girer."""

    async def positions(self, jobs: list[tuple[UUID, int]]) -> dict[tuple[UUID, int], int]:
        """Bekleyen işlerin küresel sıradaki yeri (1 = sıradaki). Yalnızca sayı döner."""
        ...


class SearchGateway(Protocol):
    """rag-service (docs/03). Kiracı, koleksiyon ve grup süzgeci karşı tarafta da uygulanır."""

    async def search(self, tenant_id: UUID, collection_ids: list[UUID], query: str, groups: tuple[str, ...],
                     top_k: int) -> list[SearchHit]:
        """Ulaşılamazsa AppError(search_unavailable)."""
        ...


class AssistantRepository(Protocol):
    async def reference_ids(self) -> tuple[set[UUID], set[UUID]]:
        """(asistan kimlikleri, bağlı koleksiyon kimlikleri) — tutarlılık göstergesi (HS)."""
        ...

    async def list(self) -> list[Assistant]: ...

    async def get(self, assistant_id: UUID) -> Assistant | None: ...

    async def count(self) -> int: ...

    async def slugs_like(self, base: str) -> set[str]: ...

    async def create(self, slug: str, name: str, description: str | None, template_slug: str | None,
                     template_version: int | None, definition: Definition, created_by: UUID | None) -> UUID: ...

    async def update(self, assistant_id: UUID, name: str, description: str | None, definition: Definition) -> None:
        ...

    async def set_collections(self, assistant_id: UUID, collection_ids: tuple[UUID, ...]) -> None: ...

    async def add_version(self, assistant_id: UUID, definition: Definition, collection_ids: tuple[UUID, ...],
                          skills_snapshot: dict, fingerprint: str, note: str, actor: str) -> int:
        """Yeni yayın sürümü (değişmez) ve etkin yayın (ADR-043); döner: sürüm numarası."""
        ...

    async def versions(self, assistant_id: UUID) -> list[AssistantVersion]: ...

    async def version(self, assistant_id: UUID, version: int) -> AssistantVersion | None: ...

    async def delete(self, assistant_id: UUID) -> None: ...

    async def set_avatar(self, assistant_id: UUID, avatar: str | None) -> None: ...

    async def save_avatar_image(self, assistant_id: UUID, image: bytes, sha256: str) -> None: ...

    async def avatar_image(self, assistant_id: UUID) -> tuple[bytes, str] | None: ...


class GuardrailRepository(Protocol):
    async def get(self) -> tuple[GuardrailSettings, datetime | None] | None: ...

    async def save(self, settings: GuardrailSettings, pack_version: int, updated_by: UUID | None) -> datetime:
        """Ayarları yazar, `applied_at` = şimdi (çağıran LiteLLM'e uyguladıktan sonra)."""
        ...


class McpRepository(Protocol):
    async def list(self) -> list[McpConnection]: ...
    async def get(self, connection_id: UUID) -> McpConnection | None: ...

    async def create(self, slug: str, name: str, catalog_slug: str | None, url: str, hosting: str,
                     server_name: str, server_id: str, created_by: UUID | None, context: str | None = None) -> UUID:
        """Aynı kısa ad → AppError(mcp_connection_exists)."""
        ...

    async def set_status(self, connection_id: UUID, status: str, note: str | None) -> None: ...
    async def set_tools(self, connection_id: UUID, tools: tuple[str, ...],
                        write_tools: tuple[str, ...] = ()) -> None: ...
    async def set_context(self, connection_id: UUID, context: str | None) -> None: ...
    async def set_note(self, connection_id: UUID, note: str | None) -> None: ...
    async def delete(self, connection_id: UUID) -> None: ...


class ApiBridge(Protocol):
    """api-bridge (ADR-051): REST API'yi MCP sunucusu olarak sunan iç servis. LiteLLM'e kaydedilecek adres ve
    bağlantı belirteci; çıkış vekilinden spec indirme ve okuma işlemini deneme."""

    def connection_url(self, tenant_id: UUID, connection_id: UUID) -> str: ...

    def connection_token(self, tenant_id: UUID, connection_id: UUID) -> str: ...

    async def fetch_spec(self, url: str) -> str: ...

    async def try_operation(self, tenant_id: UUID, connection_id: UUID, name: str, arguments: dict
                            ) -> tuple[str, bool]: ...


class McpGateway(Protocol):
    """LiteLLM MCP geçidi (ADR-021), master key ile. Sunucu etkisiz kurulur: izni takım nesnesi verir."""

    async def create_server(self, server_name: str, url: str, auth: str, secret: str | None,
                            description: str) -> str:
        """LiteLLM sunucu kimliği. Kimlik bilgisi yalnızca LiteLLM'de saklanır."""
        ...

    async def update_credentials(self, server_id: str, server_name: str, url: str, auth: str, secret: str | None,
                                 description: str) -> None: ...
    async def delete_server(self, server_id: str) -> None: ...

    async def list_tools(self, server_name: str) -> list[McpTool]:
        """Sunucunun araçları (MCP protokol ucu: readOnlyHint korunur). Ulaşılamazsa AppError(mcp_unreachable)."""
        ...

    async def set_team_permissions(self, team_id: str, permissions: dict[str, list[str]]) -> None:
        """Takımın görebileceği sunucular ve her birinde çağırabileceği araçlar (tam liste, üzerine yazar)."""
        ...


class HostResolver(Protocol):
    async def resolve(self, host: str) -> list[str]:
        """Adın IP adresleri; çözülemezse boş liste."""
        ...


class EmbedRepository(Protocol):
    async def get(self, assistant_id: UUID) -> EmbedSettings:
        """Kayıt yoksa varsayılan (kapalı, adres yok)."""
        ...

    async def save(self, assistant_id: UUID, settings: EmbedSettings) -> None: ...


class EvalRepository(Protocol):
    """Asistan değerlendirmesi (ADR-024): altın set, koşular, sonuçlar."""

    async def cases(self, assistant_id: UUID) -> list[EvalCase]: ...

    async def replace_cases(self, assistant_id: UUID, cases: list[EvalCase]) -> None: ...

    async def create_run(self, assistant_id: UUID, actor: RunActor, cases: list[EvalCase],
                         draft: dict | None, fingerprint: str | None = None) -> UUID: ...

    async def latest_done(self, assistant_id: UUID) -> LastEval | None:
        """Son biten değerlendirmenin skoru ve hangi taslakla koştuğu (ADR-043)."""
        ...

    async def run(self, run_id: UUID, *, lock: bool = False) -> EvalRun | None: ...

    async def run_cases(self, run_id: UUID) -> list[EvalCase]:
        """Koşunun başlatıldığı andaki set kopyası."""
        ...

    async def runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]: ...

    async def active_run(self, assistant_id: UUID) -> EvalRun | None: ...

    async def passages(self, collection_ids: list[UUID], min_chars: int, limit: int) -> list[Passage]:
        """Bağlı koleksiyonlardan rastgele, yeterince uzun parçalar (tablo ve dipnot hariç; hazır dokümanlar)."""
        ...

    async def active_runs(self) -> list[EvalRun]:
        """Kiracının kuyrukta ya da çalışan bütün koşuları (kurtarıcı için)."""
        ...

    async def runs_since(self, hours: int) -> int: ...

    async def set_status(self, run_id: UUID, status: RunStatus, error: str | None = None) -> None: ...

    async def results(self, run_id: UUID) -> list[CaseResult]: ...

    async def add_result(self, run_id: UUID, result: CaseResult) -> None:
        """Sonuç + sayaçlar; aynı sıra ikinci kez yazılmaz (işçi yeniden başlarsa)."""
        ...


class CaseImporter(Protocol):
    def parse(self, filename: str, data: bytes) -> list[EvalCase]:
        """Excel/CSV satırları → vakalar (doğrulanmamış). Bilinmeyen biçim: AppError(unsupported_eval_file)."""
        ...


# İş tanımları (H17): servis `uow.jobs.enqueue(...)` ile verisiyle aynı transaction'da kuyruğa koyar.
PORTAL_APP = "hisar-portal"                    # portal-api süreç içi işçisi (DBOS)
EVAL_QUEUE, EVAL_WORKFLOW = "eval", "studio.eval"
# Webhook teslimi agent-service'in webhook-worker'ında; sözleşme agent_service.ports ile aynı (servisler birbirini
# import etmez)
WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW = "hisar-webhook", "webhook", "harness.deliver_webhook"


def eval_job(tenant_id: UUID, run_id: UUID) -> Job:
    """Değerlendirme koşusu (ADR-024): kiracı başına bölümlü, indekslemeden ayrı kuyruk."""
    return Job(PORTAL_APP, EVAL_QUEUE, EVAL_WORKFLOW, f"eval:{run_id}", (tenant_id, run_id), partition=str(tenant_id))


# Modüller arası olaylar (HS adım 3, K2): abone listesi açık ve tek yerde; tüketiciler portal-api süreç içi işçisinde
EVENTS_QUEUE = "events"
ON_COLLECTION_DELETED_STUDIO = "studio.on_collection_deleted"
ON_COLLECTION_DELETED_CONVERSATIONS = "conversations.on_collection_deleted"
ON_ASSISTANT_DELETED_CONVERSATIONS = "conversations.on_assistant_deleted"
EVENT_SUBSCRIPTIONS = (
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_COLLECTION_DELETED_STUDIO),
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_COLLECTION_DELETED_CONVERSATIONS),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, ON_ASSISTANT_DELETED_CONVERSATIONS),
)


def webhook_job(tenant_id: UUID, delivery_id: UUID) -> Job:
    return Job(WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, f"wh:{delivery_id}", (tenant_id, delivery_id))


class EmbedSessionStore(Protocol):
    """Gömme oturumları (ADR-020): anahtar belirtecin özeti, ömür = belirteç ömrü."""

    async def put(self, digest: str, session: EmbedSession, ttl_s: int) -> None: ...

    async def get(self, digest: str) -> EmbedSession | None: ...


class GuardrailGateway(Protocol):
    """LiteLLM koruyucuları (ADR-019): kiracı başına, ad ekine göre (içerik filtresi "", sağlama "-sagla")
    koruyucu + politika + takım bağı. Yeniden uygulanabilir. Parametre None → o koruyucunun bağı kalkar."""

    async def apply(self, tenant_id: UUID, team_alias: str, guardrails: dict[str, dict | None]) -> None:
        """Takım adı benzersiz değil: bağdan önce adın tek ve bu kiracının takımı olduğu doğrulanır;
        değilse AppError(guardrail_conflict). Ulaşılamazsa AppError(guardrail_unavailable)."""
        ...


class AssistantGateway(Protocol):
    """Asistan koşusu (agent-service, harness `Runs` sözleşmesi; HS 4c). Anahtar kiracının portal sohbet ya da
    gömme anahtarıdır (ADR-009). Onay kararı `metadata.hisar_action` ile gelir (devam komutu olarak gider)."""

    async def ask(self, api_key: str, assistant: str, messages: list[ChatMessage], metadata: dict) -> ChatAnswer:
        """`assistant`: `assistant:<slug>`. Ulaşılamazsa AppError(assistant_unavailable); geçersiz anahtar
        AppError(invalid_api_key)."""
        ...

    def stream(self, api_key: str, assistant: str, messages: list[ChatMessage],
               metadata: dict) -> AsyncIterator[ChatEvent]:
        """Akış: ChatDelta / ChatProgress olayları, sonda ChatAnswer. Hatalar `ask` ile aynı AppError'lar."""
        ...


class ModelGateway(Protocol):
    """Düz model çağrısı (playground, yargıç, soru önerisi): ajan koşusu değil; OpenAI uyumlu uç (agent-service
    üzerinden LiteLLM, ADR-009). Doküman ve araç yok."""

    async def ask(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
                  temperature: float | None = None) -> ChatAnswer:
        ...

    def stream(self, api_key: str, model: str, messages: list[ChatMessage], system: str | None = None,
               temperature: float | None = None) -> AsyncIterator[ChatEvent]:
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


class ServiceProbe(Protocol):
    """Panel › servis durumu: iç servislerin sağlığı ve indeksleme kuyruğu (yalnızca durum, ayrıntı yok)."""

    async def check(self) -> dict[str, tuple[bool, int | None]]:
        """ad → (çalışıyor mu, kuyruk/sayı varsa)"""
        ...


class BillingRepository(Protocol):
    """Kurum fiyatı (ADR-030): okuma; yazma yalnızca operatör (OpsDirectory.set_billing)."""

    async def get(self) -> Billing: ...


class QuestionInsightRepository(Protocol):
    """Soru konuları (ADR-033): kurum ayarı, maskeli soru yakalama, k-anonim konular."""

    async def setting(self) -> tuple[bool, str | None, str | None, datetime | None]: ...

    async def enabled(self) -> bool: ...

    async def set_enabled(self, enabled: bool, actor: str) -> None: ...

    async def capture(self, assistant_slug: str, person: str, question: str, not_found: bool) -> None: ...

    async def topics(self, assistant_slug: str) -> tuple[list[dict], datetime | None]: ...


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


class FeedbackRepository(Protocol):
    """Sohbet geri bildirimi (ADR-036): sahibinin kaydı; yöneticiye yalnızca sayı ve paylaşılmış (maskeli) aday."""

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]: ...

    async def upsert(self, user_id: UUID, conversation_id: UUID, seq: int, target: Target, fb: FeedbackInput,
                     question: str | None, answer: str | None, sources: list[dict]) -> None: ...

    async def delete(self, user_id: UUID, conversation_id: UUID, seq: int) -> bool: ...

    async def for_conversation(self, user_id: UUID, conversation_id: UUID) -> dict[int, Feedback]: ...

    async def satisfaction(self, assistant_id: UUID, start: datetime, end: datetime) -> Satisfaction: ...

    async def ratings_daily(self, slug: str, start: datetime, end: datetime) -> list[tuple[date, int, int]]: ...

    async def satisfaction_by_slug(self, slug: str, start: datetime, end: datetime) -> Satisfaction: ...

    async def pending_candidates(self) -> int: ...

    async def counts_by_slug(self, start: datetime, end: datetime) -> dict[str, tuple[int, int]]:
        """Asistan slug'ı → (👍, 👎); genel ve koleksiyon sohbeti yerleşik slug'larına (ADR-038)."""
        ...

    async def candidates(self, assistant_id: UUID, limit: int) -> list[Candidate]: ...

    async def candidate(self, candidate_id: UUID, *, lock: bool = False) -> tuple[UUID | None, Candidate] | None: ...

    async def set_candidate_status(self, candidate_id: UUID, status: str) -> None: ...


class TxtResolver(Protocol):
    async def txt(self, name: str) -> list[str]:
        """TXT değerleri; çözülemezse boş liste."""
        ...


class LimitHistory(Protocol):
    async def recent(self, limit: int) -> list[dict]:
        """audit_log `limit.changed`: {key, detail{old, new, by, reason, reset?}, created_at}."""
        ...


class ConversationRepository(Protocol):
    """Portal konuşma geçmişi (ADR-032): her işlem sahibi kullanıcıya süzülü."""

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri — tutarlılık göstergesi (HS)."""
        ...

    async def list(self, user_id: UUID, target: Target, limit: int) -> list[Conversation]: ...

    async def get(self, user_id: UUID, conversation_id: UUID, lock: bool = False) -> Conversation | None: ...

    async def messages(self, conversation_id: UUID, last: int | None = None) -> list[StoredMessage]: ...

    async def create(self, user_id: UUID, target: Target, title: str,
                     conversation_id: UUID | None = None) -> Conversation:
        """`conversation_id`: önceden seçilmiş kimlik (sandbox çalışma alanı anahtarı, ADR-053); yoksa üretilir."""
        ...

    async def append(self, conversation: Conversation, messages: list[StoredMessage]) -> None: ...

    async def delete(self, user_id: UUID, conversation_id: UUID) -> bool: ...

    async def delete_all(self, user_id: UUID) -> int: ...


class AssistantRunRepository(Protocol):
    """Asistan koşu özetleri (ADR-031): içeriksiz, yalnızca okuma; değerlendirme koşuları hariç."""

    async def per_assistant(self, start: date, end: date, slug: str | None = None) -> list[dict]: ...

    async def daily(self, start: date, end: date, slug: str | None = None) -> list[dict]: ...

    async def errors_by_category(self, start: date, end: date, slug: str | None = None) -> list[dict]: ...

    async def guard_blocks(self, start: date, end: date, slug: str | None = None) -> list[dict]: ...

    async def connections(self, start: date, end: date, slug: str | None = None) -> list[dict]: ...

    async def recent_errors(self, start: date, end: date, limit: int, slug: str | None = None) -> list[dict]: ...

    async def list_runs(self, start: date, end: date, slug: str | None, channel: str | None, finish: str | None,
                        limit: int, before: datetime | None = None) -> list[dict]: ...

    async def get_run(self, run_id: UUID) -> dict | None: ...


class AttachmentRepository(Protocol):
    """Sohbet ekleri (göç 0030, ADR-038): çıkarılan metin; yalnızca sahibi, bağlanmamışken silinebilir."""

    async def create(self, user_id: UUID, filename: str, doc_type: str, content: str, truncated: bool
                     ) -> Attachment: ...

    async def pending(self, user_id: UUID, ids: list[UUID]) -> list[Attachment]: ...

    async def for_conversation(self, conversation_id: UUID) -> list[Attachment]: ...

    async def link(self, ids: list[UUID], conversation_id: UUID, seq: int) -> None: ...

    async def delete_pending(self, user_id: UUID, attachment_id: UUID) -> str | bool: ...

    async def set_raw(self, attachment_id: UUID, key: str, ttl_h: int) -> None: ...


class GeneratedFileRepository(Protocol):
    async def get(self, file_id: UUID) -> GeneratedFile | None: ...


class SandboxFiles(Protocol):
    """Sandbox dosyaları (ADR-042): ham ek yaz / sil, üretilen dosyayı oku."""

    async def put_raw(self, key: str, data: bytes, content_type: str) -> None: ...

    async def delete_raw(self, key: str) -> None: ...

    async def read_generated(self, key: str) -> bytes | None: ...


class PublishRulesRepository(Protocol):
    """Kurumun yayın kuralları (göç 0036, ADR-043)."""

    async def get(self) -> PublishRules: ...

    async def save(self, min_eval_score: int | None, require_eval: bool, actor: str) -> None: ...


class SkillRepository(Protocol):
    """Kurum skill'leri (ADR-045): taslak + değişmez sürümler."""

    async def list(self) -> list[TenantSkill]: ...
    async def get(self, slug: str) -> TenantSkill | None: ...
    async def count(self) -> int: ...
    async def create(self, slug: str, content: SkillContent, actor: str) -> None: ...
    async def update(self, slug: str, content: SkillContent, actor: str) -> None: ...
    async def delete(self, slug: str) -> None: ...
    async def add_version(self, slug: str, content: SkillContent, note: str, warnings: int, actor: str) -> int: ...
    async def versions(self, slug: str) -> list[SkillVersion]: ...
    async def version(self, slug: str, version: int) -> SkillVersion | None: ...
    async def published(self) -> dict[str, tuple[int, SkillContent]]: ...
    async def usage(self, slug: str) -> list[SkillUsage]: ...


class AgentSettingsRepository(Protocol):
    """Kurum talimatı (göç 0034)."""

    async def get(self) -> AgentSettings: ...

    async def save(self, instructions: str, actor: str) -> None: ...


class GeneralAssistantRepository(Protocol):
    """Genel asistan ayarı (göç 0028, ADR-037): satır yoksa varsayılan (açık, talimatsız)."""

    async def get(self) -> GeneralAssistantSettings: ...

    async def save(self, enabled: bool, instructions: str, actor: str) -> None: ...


class WebhookRepository(Protocol):
    """Kurumun webhook'ları ve teslim kaydı (göç 0041, ADR-048)."""

    async def list(self) -> list: ...

    async def get(self, webhook_id: UUID): ...

    async def create(self, url: str, events: tuple[str, ...], secret: str, actor: str) -> UUID: ...

    async def delete(self, webhook_id: UUID) -> None: ...

    async def set_secret(self, webhook_id: UUID, secret: str) -> None: ...

    async def activate(self, webhook_id: UUID) -> None: ...

    async def add_delivery(self, webhook_id: UUID, event: str, payload: dict) -> UUID: ...

    async def deliveries(self, webhook_id: UUID, limit: int) -> list: ...


class SandboxDomainRepository(Protocol):
    """Kurumun sandbox ağ izin listesi (göç 0046, ADR-053)."""

    async def list(self) -> list: ...

    async def add(self, domain: str, note: str | None, actor: str): ...

    async def delete(self, domain_id: UUID) -> str | None: ...


class ToolRuleRepository(Protocol):
    """Kurum araç kuralları (göç 0042, ADR-049)."""

    async def list(self) -> list: ...

    async def get(self, rule_id: UUID): ...

    async def create(self, rule, connection_id: UUID, actor: str) -> UUID: ...

    async def update(self, rule_id: UUID, rule, connection_id: UUID) -> None: ...

    async def delete(self, rule_id: UUID) -> None: ...

    async def reorder(self, ids: list[UUID]) -> None: ...


class ApiConnectionRepository(Protocol):
    """REST API bağlantıları (göç 0044, ADR-051)."""

    async def create(self, connection_id: UUID, auth: str, auth_name: str | None, secret_enc: str | None,
                     source: str, title: str | None, version: str | None, operations: list) -> None: ...

    async def get(self, connection_id: UUID): ...

    async def operations(self, connection_id: UUID) -> list: ...

    async def set_secret(self, connection_id: UUID, auth: str, auth_name: str | None,
                         secret_enc: str | None) -> None: ...


class TenantUnitOfWork(Protocol):
    """Tek kiracı bağlamında tek işlem: repository'ler aynı tenant_session'ı paylaşır."""

    jobs: Jobs                   # iş kuyruğu: veriyle aynı transaction (H17)
    events: Events               # modüller arası olaylar: veriyle aynı transaction (HS)
    users: UserRepository
    tenants: TenantRepository
    audit: AuditLog
    idempotency: IdempotencyStore
    collections: CollectionRepository
    documents: DocumentRepository
    assistants: AssistantRepository
    guardrails: GuardrailRepository
    embeds: EmbedRepository
    mcp: McpRepository
    evals: EvalRepository
    billing: BillingRepository
    runs: AssistantRunRepository
    conversations: ConversationRepository
    limits: LimitsService
    questions: QuestionInsightRepository
    sso: SsoRepository
    feedback: FeedbackRepository
    general_assistant: GeneralAssistantRepository
    agent_settings: AgentSettingsRepository
    publish_rules: PublishRulesRepository
    skills: SkillRepository
    generated_files: GeneratedFileRepository
    attachments: AttachmentRepository
    webhooks: WebhookRepository
    sandbox_domains: SandboxDomainRepository
    tool_rules: ToolRuleRepository
    api_connections: ApiConnectionRepository
    approvals: Approvals         # onay (dört göz): platform sözleşmesi (HS)
    limit_history: LimitHistory

    async def effective_limits(self) -> Mapping[Limit, int]: ...


class TenantScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[TenantUnitOfWork]: ...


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


class ModelPriceLog(Protocol):
    """model_prices (göç 0019): liste fiyatı geçmişi, yalnızca eklenir; hisar_ops okur/yazar."""

    async def latest(self) -> dict[str, PriceChange]: ...

    async def history(self, model: str, limit: int) -> list[PriceChange]: ...

    async def add(self, change: PriceChange) -> PriceChange: ...


class ModelDeployments(Protocol):
    """LiteLLM veritabanındaki modeller (ADR-030 eki): yalnızca hisar- kimlikli olanlar yönetilir."""

    async def sync(self, desired: list[dict]) -> tuple[int, int, int]:
        """İstenen listeye eşitler. Döner: (eklenen, güncellenen, silinen)."""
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


class OpsMcpQueue(Protocol):
    async def pending(self) -> list[dict]: ...

    async def tenant_of(self, connection_id) -> object | None: ...

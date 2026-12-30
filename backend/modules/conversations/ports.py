"""conversations modülünün dış bağımlılıkları (ANAYASA §4): kendi tabloları, kiracı işlemi, soru konusu gömmesi ve
saklama. Servisler yalnızca bunları bilir."""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID

from hisar_core.limits import Limit, LimitsService
from modules.connections.contract import McpLookup
from modules.conversations.contract import (
    Attachment,
    Candidate,
    Conversation,
    Feedback,
    FeedbackInput,
    Project,
    ProjectPrompt,
    ProjectShare,
    Satisfaction,
    SharedScope,
    StoredMessage,
    Target,
)
from modules.evaluation.contract import EvalRecords
from modules.knowledge.contract import CollectionLookup
from modules.platform.contract import AuditLog, Idempotency, Members, TenantAccount
from modules.studio.contract import AssistantLookup, GeneralAssistantLookup


class QuestionInsightRepository(Protocol):
    """Soru konuları (ADR-033): kurum ayarı, maskeli soru yakalama, k-anonim konular."""

    async def setting(self) -> tuple[bool, str | None, str | None, datetime | None]: ...

    async def enabled(self) -> bool: ...

    async def set_enabled(self, *, enabled: bool, actor: str) -> None: ...

    async def capture(self, assistant_slug: str, person: str, question: str, *, not_found: bool) -> None: ...

    async def topics(self, assistant_slug: str) -> tuple[list[dict[str, Any]], datetime | None]: ...

    async def all_topics(self, limit: int = 30) -> list[dict[str, Any]]:
        """Bütün asistanların konuları, en çok sorulan önce (assistant_slug, label, questions, people, not_found)."""
        ...


class FeedbackRepository(Protocol):
    """Sohbet geri bildirimi (ADR-036): sahibinin kaydı; yöneticiye yalnızca sayı ve paylaşılmış (maskeli) aday."""

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]: ...

    async def upsert(self, user_id: UUID, conversation_id: UUID, seq: int, target: Target, fb: FeedbackInput,
                     question: str | None, answer: str | None, sources: list[dict[str, Any]]) -> None: ...

    async def delete(self, user_id: UUID, conversation_id: UUID, seq: int) -> bool: ...

    async def for_conversation(self, user_id: UUID, conversation_id: UUID) -> dict[int, Feedback]: ...

    async def satisfaction(self, assistant_id: UUID, start: datetime, end: datetime) -> Satisfaction: ...

    async def ratings_daily(self, slug: str, start: datetime, end: datetime, assistant_id: UUID | None = None, *,
                            timezone: str) -> list[tuple[date, int, int]]:
        """Günlük 👍 / 👎; gün kurumun diliminde (`timezone`, IANA; BK D3)."""
        ...

    async def satisfaction_by_slug(self, slug: str, start: datetime, end: datetime) -> Satisfaction: ...

    async def pending_candidates(self) -> int: ...

    async def counts_by_slug(self, start: datetime, end: datetime,
                             slugs: Mapping[UUID, str]) -> dict[str, tuple[int, int]]:
        """Asistan slug'ı → (👍, 👎); `slugs` asistan kimliği → kısa ad (studio, çağıranın işleminde); genel ve
        koleksiyon sohbeti yerleşik slug'larına (ADR-038)."""
        ...

    async def candidates(self, assistant_id: UUID, limit: int) -> list[Candidate]: ...

    async def candidate(self, candidate_id: UUID, *, lock: bool = False) -> tuple[UUID | None, Candidate] | None: ...

    async def set_candidate_status(self, candidate_id: UUID, status: str) -> None: ...


class ConversationRepository(Protocol):
    """Portal konuşma geçmişi (ADR-032): her işlem sahibi kullanıcıya süzülü."""

    async def target_ids(self) -> tuple[set[UUID], set[UUID]]:
        """Konuşmaların işaret ettiği (asistan, koleksiyon) kimlikleri — tutarlılık göstergesi (HS)."""
        ...

    async def list(self, user_id: UUID, target: Target | None, limit: int,
                   project_id: UUID | None = None) -> list[Conversation]:
        """`project_id`: yalnızca o projenin sohbetleri (KPA)."""
        ...

    async def get(self, user_id: UUID, conversation_id: UUID, *, lock: bool = False) -> Conversation | None: ...

    async def messages(self, conversation_id: UUID, last: int | None = None) -> list[StoredMessage]:
        """Adımların kendisi dönmez (`steps` boş): yalnızca sayı ve süre."""
        ...

    async def steps(self, conversation_id: UUID, seq: int) -> list[dict[str, Any]] | None:
        """İletinin saklanan adımları; saklanmamışsa boş, ileti yoksa None."""
        ...

    async def create(self, user_id: UUID, target: Target, title: str,
                     conversation_id: UUID | None = None, project_id: UUID | None = None) -> Conversation:
        """`conversation_id`: önceden seçilmiş kimlik (sandbox çalışma alanı anahtarı, ADR-053); yoksa üretilir.
        `project_id`: kişisel projenin sohbeti (KPA; yalnızca genel hedef); projedeki yetkiyi servis denetler."""
        ...

    async def append(self, conversation: Conversation, messages: list[StoredMessage]) -> None:
        """Adımları yazılamayan ileti adımsız yazılır (KAY K1)."""
        ...

    async def summary(self, conversation_id: UUID) -> tuple[str, int] | None:
        """Saklı özet (AM2): (metin, özete giren son iletinin sırası); yoksa None."""
        ...

    async def set_summary(self, conversation_id: UUID, text: str, upto_seq: int) -> None: ...

    async def delete(self, user_id: UUID, conversation_id: UUID) -> bool: ...

    async def delete_all(self, user_id: UUID) -> list[UUID]:
        """Silinen konuşmaların kimlikleri (silen ifadeden; nesne temizliği için)."""
        ...


class ProjectRepository(Protocol):
    """Kişisel projeler (göç 0128, 0131): her işlem kuruma süzülü. `find` ve `shared` başkasının projesini de verir:
    yetkiye çağıran tek kuralla karar verir (`services/project_access.py`)."""

    async def list(self, owner_id: UUID) -> list[Project]:
        """Kişinin kendi projeleri, en son güncellenen önce."""
        ...

    async def shared(self, user_id: UUID, groups: Sequence[str], scope: SharedScope, limit: int) -> list[Project]:
        """Başkalarının kişiye / gruplarına ya da bütün kuruma açtığı projeler, en son güncellenen önce. `instructions`
        kart için kısaltılmıştır."""
        ...

    async def count(self, owner_id: UUID) -> int: ...

    async def lock_owner(self, user_id: UUID) -> None:
        """Kişinin proje yazmalarını işlem sonuna kadar sıralar (eşzamanlı açmada sayı sınırı aşılmaz)."""
        ...

    async def lock(self, project_id: UUID) -> bool:
        """Projeye yazmaları (prompt, paylaşım) işlem sonuna kadar sıralar; proje yoksa False."""
        ...

    async def lock_for_delete(self, project_id: UUID) -> bool:
        """`lock` gibi, ayrıca projede yeni sohbet açılmasını da bekletir."""
        ...

    async def lock_for_chat(self, project_id: UUID) -> bool:
        """Proje işlem sonuna kadar silinemez, yazılabilir. Süren silmeyi bekler; proje yoksa False."""
        ...

    async def find(self, project_id: UUID, viewer_id: UUID) -> Project | None:
        """Kurumdaki proje, sahibi kim olursa olsun; sohbet sayısı `viewer_id`'nindir."""
        ...

    async def previews(self, project_ids: Collection[UUID], viewer_id: UUID) -> list[Project]:
        """`find` gibi, birden çok proje için; `instructions` kısaltılmıştır (`shared`)."""
        ...

    async def create(self, owner_id: UUID, name: str, instructions: str) -> Project: ...

    async def update(self, project_id: UUID, viewer_id: UUID, name: str, instructions: str, *, version: int,
                     by_other: bool) -> Project | None:
        """Sürüm koşullu yazma: `version` artık güncel değilse (ya da proje yoksa) None, hiçbir şey yazılmaz."""
        ...

    async def bump(self, project_id: UUID) -> int:
        """Paylaşım değişti: yeni sürüm. Güncellenme zamanı değişmez."""
        ...

    async def conversation_ids(self, user_id: UUID, project_id: UUID) -> list[UUID]:
        """Kişinin projedeki sohbetleri (silmede resim anahtarları için)."""
        ...

    async def others_conversation_count(self, owner_id: UUID, project_id: UUID) -> int: ...

    async def delete(self, owner_id: UUID, project_id: UUID) -> list[UUID] | None:
        """Proje ve sahibinin sohbetleri; başkalarının sohbetleri projesiz kalır. Silinen sohbetlerin kimlikleri
        (silen ifadeden); proje yoksa None."""
        ...


class ProjectShareRepository(Protocol):
    """Proje paylaşımları (göç 0131, PPY)."""

    async def for_projects(self, project_ids: Collection[UUID]) -> dict[UUID, list[ProjectShare]]:
        """Proje → paylaşım satırları, eklenme sırasıyla; paylaşımı olmayan proje sonuçta yoktur."""
        ...

    async def add(self, project_id: UUID, share: ProjectShare) -> None: ...

    async def remove(self, project_id: UUID, share: ProjectShare) -> None:
        """Öznenin satırı (yetkisinden bağımsız)."""
        ...


class ProjectPromptRepository(Protocol):
    """Projenin hazır prompt'ları (göç 0130, PPY): her işlem projeye süzülü; projedeki yetkiyi servis denetler."""

    async def list(self, project_id: UUID) -> list[ProjectPrompt]: ...

    async def count(self, project_id: UUID) -> int: ...

    async def get(self, project_id: UUID, prompt_id: UUID) -> ProjectPrompt | None: ...

    async def create(self, project_id: UUID, name: str, body: str) -> ProjectPrompt: ...

    async def update(self, project_id: UUID, prompt_id: UUID, name: str, body: str, *,
                     version: int) -> ProjectPrompt | None:
        """Sürüm koşullu yazma; `version` güncel değilse None."""
        ...

    async def delete(self, project_id: UUID, prompt_id: UUID) -> bool: ...


class AttachmentRepository(Protocol):
    """Sohbet ekleri (göç 0030, ADR-038): çıkarılan metin ya da resim anahtarı (göç 0126, GR); yalnızca sahibi,
    bağlanmamışken silinebilir."""

    async def create(self, user_id: UUID, filename: str, doc_type: str, content: str, *, truncated: bool
                     ) -> Attachment: ...

    async def pending(self, user_id: UUID, ids: list[UUID]) -> list[Attachment]: ...

    async def for_conversation(self, conversation_id: UUID) -> list[Attachment]: ...

    async def link(self, ids: list[UUID], conversation_id: UUID, seq: int) -> None: ...

    async def delete_pending(self, user_id: UUID, attachment_id: UUID) -> Attachment | None:
        """Silinen gönderilmemiş ek (ham dosyası ya da resmi çağıranca silinir); yoksa None."""
        ...

    async def set_raw(self, attachment_id: UUID, key: str, ttl_h: int) -> None: ...

    async def create_image(self, user_id: UUID, attachment_id: UUID, filename: str, key: str) -> Attachment:
        """Resim eki (GR): metinsiz satır, nesne anahtarıyla."""
        ...

    async def image_keys(self, user_id: UUID, conversation_id: UUID | None = None,
                         conversation_ids: list[UUID] | None = None) -> list[str]:
        """Kişinin (verilirse o konuşmanın ya da konuşmaların, ör. bir projenin; KPA) konuşmalarına bağlı resim
        anahtarları — tek sorgu."""
        ...


class RateLimiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...


class PublishedSkills(Protocol):
    """Kurumun yayınlanmış skill'leri (studio tablosu; bileşim studio'nun deposunu bağlar): taslak doğrulamasında
    yalnızca adları okunur."""

    async def published(self) -> Mapping[str, object]: ...


class ConversationsUnit(Protocol):
    """Kiracı bağlamlı tek transaction: conversations tabloları + denetim ve idempotency (platform) + kısıtlar.
    Bileşimin kiracı işlemi sağlar (M6 K3). Diğer modüllerin verisi sahiplerinin dar okuma sözleşmeleriyle: `users`,
    `tenants` (platform), `assistants`, `general_assistant`, `skills` (studio), `collections` (knowledge), `mcp`
    (connections), `evals` (evaluation; aday sete eklenir). Maskeleme portunun uygulaması kendi verisini aynı
    işlemden okur."""
    @property
    def conversations(self) -> ConversationRepository: ...
    @property
    def attachments(self) -> AttachmentRepository: ...
    @property
    def projects(self) -> ProjectRepository: ...
    @property
    def project_prompts(self) -> ProjectPromptRepository: ...
    @property
    def project_shares(self) -> ProjectShareRepository: ...
    @property
    def feedback(self) -> FeedbackRepository: ...
    @property
    def questions(self) -> QuestionInsightRepository: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def idempotency(self) -> Idempotency: ...
    @property
    def users(self) -> Members: ...
    @property
    def tenants(self) -> TenantAccount: ...
    @property
    def assistants(self) -> AssistantLookup: ...
    @property
    def general_assistant(self) -> GeneralAssistantLookup: ...
    @property
    def skills(self) -> PublishedSkills: ...
    @property
    def collections(self) -> CollectionLookup: ...
    @property
    def mcp(self) -> McpLookup: ...
    @property
    def evals(self) -> EvalRecords: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...

    @property
    def limits(self) -> LimitsService:
        """Kurumun kısıt değerleri (platform mekanizması, `limit.changed` aynı işlemde). conversations yalnızca kurumun
        sohbette resim anahtarını (`Limit.IMAGE_INPUT_ALLOWED`, GR K4) aralık içinde yazar; başka kısıt yazmaz."""
        ...


ConversationsScope = Callable[[UUID], AbstractAsyncContextManager[ConversationsUnit]]


# --- ingest-worker işleri: soru konusu gömmesi (ADR-033) ve saklama (ADR-032) -----------------------------
class QuestionStore(Protocol):
    """Soru konuları (ADR-033): bir kurumun RLS bağlamında."""

    async def enabled(self) -> bool: ...

    async def purge(self, older_than: timedelta) -> int: ...

    async def unembedded(self, limit: int) -> list[tuple[UUID, str]]: ...

    async def set_embedding(self, question_id: UUID, vector: list[float]) -> None: ...

    async def assistants(self) -> list[str]: ...

    async def recent(self, slug: str, limit: int) -> list[dict[str, Any]]: ...

    async def neighbours(self, slug: str, question_id: UUID, max_distance: float, limit: int) -> list[UUID]: ...

    async def replace_topics(self, slug: str, topics: list[dict[str, Any]]) -> None: ...


class QuestionScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[QuestionStore]: ...


class QuestionEmbedder(Protocol):
    async def embed_questions(self, texts: list[str], tenant_id: UUID) -> list[list[float]]: ...


class RetentionStore(Protocol):
    async def purge_conversations(self, older_than: timedelta) -> int: ...

    async def purge_pending_attachments(self, older_than: timedelta) -> int: ...

    async def clear_expired_raw(self) -> int: ...

    def released_images(self) -> list[str]:
        """Bu kapsamda silinen satırların resim anahtarları (konuşmayla ya da gönderilmeden giden; GR): nesneleri
        çağıran işlem sonrası siler."""
        ...

    async def image_keys(self) -> set[str]:
        """Kurumun bütün resim satırlarının anahtarları (süpürücü yetim nesneyi bununla ayırır)."""
        ...


RetentionScope = Callable[[UUID], AbstractAsyncContextManager[RetentionStore]]


class TenantPresence(Protocol):
    """Kurum kaydı, durumundan bağımsız (bekleyen, reddedilen, askıdaki dahil) hâlâ var mı (GR K9 süpürücüsü,
    security koşul 6): toptan silmeden önce dizinden ayrı ikinci denetim. Uygulaması bileşimde (platform kaydı)."""

    async def exists(self, tenant_id: UUID) -> bool: ...

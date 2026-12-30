"""conversations servis sözleşmeleri (M5): portal router'ları, gömme ve asistan içgörüleri bunları çağırır; uygulama
`modules/conversations/services` (bağlama `dependencies.py`). `ConversationsTablesFor`: portalın kiracı işlemi
conversations tablolarını aynı transaction'da kurar (M2–M4 deseni). `StorageMasker`: saklanan metnin maskelenmesi
(soru konuları, paylaşılan geri bildirim) — koruma kuralları platformun; uygulama bağlamada verilir (M5 K1 a)."""
from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any, BinaryIO, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from modules.conversations.contract.chat import ChatAnswer, ChatEvent, ChatMessage
from modules.conversations.contract.records import (
    Attachment,
    Candidate,
    Conversation,
    Feedback,
    Project,
    ProjectInstructions,
    ProjectPrompt,
    QuestionInsightsView,
    StoredMessage,
    Target,
)
from modules.evaluation.contract import EvalCase
from modules.studio.contract import Definition

# (oturum, kiracı) → conversations, attachments, feedback, questions
ConversationsTablesFor = Callable[[Any, UUID], Any]


class StorageMasker(Protocol):
    async def for_tenant(self, uow: Any) -> Callable[[str, int], str]:
        """Kurumun koruma kuralları + desen paketi, MASKE kipinde, çağıranın işleminde okunur: (metin, en çok
        karakter) → maskeli metin."""
        ...


class Chat(Protocol):
    """Asistan / koleksiyon / genel asistan / düz model çağrısı (durumsuz); `stream_*` eşi yazıldıkça iletir.
    `summary`: konuşmanın saklı özeti (AM2; None → özet kipi kapalı)."""

    async def ask(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                  attachments: list[dict[str, Any]] | None = None, summary: str | None = None) -> ChatAnswer: ...

    async def ask_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                            draft: tuple[Definition, list[UUID]] | None = None,
                            attachments: list[dict[str, Any]] | None = None, action: dict[str, Any] | None = None,
                            workspace: UUID | None = None, summary: str | None = None) -> ChatAnswer: ...

    async def ask_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                          messages: list[ChatMessage]) -> ChatAnswer: ...

    async def ask_general(self, actor: Principal, messages: list[ChatMessage],
                          attachments: list[dict[str, Any]] | None = None, workspace: UUID | None = None,
                          summary: str | None = None,
                          project_instructions: ProjectInstructions | None = None) -> ChatAnswer:
        """`project_instructions`: kişisel projenin sunucudaki kayıttan okunan talimatı (KPA) ve paylaşılmış sayılıp
        sayılmadığı (PPY); yoksa gönderilmez."""
        ...

    async def stream(self, actor: Principal, collection_id: UUID, messages: list[ChatMessage],
                     attachments: list[dict[str, Any]] | None = None,
                     summary: str | None = None) -> AsyncIterator[ChatEvent]: ...

    async def stream_assistant(self, actor: Principal, assistant_id: UUID, messages: list[ChatMessage],
                               draft: tuple[Definition, list[UUID]] | None = None,
                               attachments: list[dict[str, Any]] | None = None, action: dict[str, Any] | None = None,
                               workspace: UUID | None = None,
                               summary: str | None = None) -> AsyncIterator[ChatEvent]: ...

    async def stream_preview(self, actor: Principal, definition: Definition, collection_ids: list[UUID],
                             messages: list[ChatMessage]) -> AsyncIterator[ChatEvent]: ...

    async def stream_general(self, actor: Principal, messages: list[ChatMessage],
                             attachments: list[dict[str, Any]] | None = None, workspace: UUID | None = None,
                             summary: str | None = None,
                             project_instructions: ProjectInstructions | None = None) -> AsyncIterator[ChatEvent]: ...


class Conversations(Protocol):
    """Portal konuşma geçmişi (ADR-032): yalnızca sahibi görür; sohbet cevabı konuşmaya yazılır."""

    async def list(self, actor: Principal, target: Target | None, project_id: UUID | None = None
                   ) -> list[Conversation]:
        """`project_id`: o projedeki kendi sohbetlerin (projeye erişimin yoksa 404 `project_not_found`; kurumda
        projeler kapalıysa 403 `projects_disabled`). Projesine artık erişemediğin sohbet `project_lost` ile gelir
        (`get`'te de); projesi silinmiş sohbet olağan sohbettir."""
        ...

    async def get(self, actor: Principal, conversation_id: UUID) -> tuple[Conversation, list[StoredMessage]]: ...

    async def steps(self, actor: Principal, conversation_id: UUID, seq: int) -> list[dict[str, Any]]:
        """Kendi konuşmandaki cevabın saklanan araç adımları (KAY); saklanmamışsa boş, ileti yoksa 404."""
        ...

    async def delete(self, actor: Principal, conversation_id: UUID) -> None: ...

    async def delete_all(self, actor: Principal) -> int: ...

    async def ask(self, actor: Principal, target: Target, conversation_id: UUID | None, message: str,
                  attachment_ids: list[UUID] | None = None, action: dict[str, Any] | None = None,
                  project_id: UUID | None = None) -> ChatAnswer:
        """`project_id` (KPA): yalnızca genel hedefte yeni sohbet açarken (aksi 422); projeye erişimin yoksa 404
        `project_not_found`. Proje sohbetine devamda proje konuşmanın kendi kaydından okunur; yetki ve talimat her
        turda güncel kayıttan, erişim kalktıysa ya da kurumda projeler kapalıysa talimat eklenmez. Cevap beklenirken
        başkasının projesi silinir ya da paylaşımı kalkarsa yeni sohbet projesiz kaydedilir; kendi projen silindiyse
        404 ve cevap kaydedilmez."""
        ...

    async def stream(self, actor: Principal, target: Target, conversation_id: UUID | None, message: str,
                     attachment_ids: list[UUID] | None = None, action: dict[str, Any] | None = None,
                     project_id: UUID | None = None) -> AsyncIterator[ChatEvent]: ...

    async def attachments(self, actor: Principal, conversation_id: UUID) -> list[Attachment]: ...

    async def draft_attachments(self, actor: Principal, attachment_ids: list[UUID]) -> list[dict[str, Any]]:
        """Taslak deneme (playground, saklanmaz; SB): kullanıcının gönderilmemiş ekleri modele gidecek biçimde.
        Konuşmaya bağlanmaz; bağlanmayan ek süresi dolunca silinir (ADR-038)."""
        ...


class Projects(Protocol):
    """Kişisel projeler (KPA, ADR-110; paylaşım PPY Ek 1). Erişim tek kuraldan (`domain/project_access.py`): sahip,
    düzenleyen, görüntüleyen; erişimi olmayan (kurum yöneticisi dahil), başka kurum ve olmayan 404
    `project_not_found`, yetkisi yetmeyen 403 `forbidden`. Kurumun `projects_per_user` kısıtı 0 ise her işlem 403
    `projects_disabled` (veri silinmez). Talimat kayıtta kurumun koruma profiliyle (girdi tarafı) denetlenir: engel
    `content_blocked`, koruma servisi yok ya da yargıç denetleyemedi 503 `guard_service_unavailable`; saklanan metin
    denetimin uyguladığı (maskeli) metindir. Ad ve talimat loglanmaz, denetim kaydına yazılmaz."""

    async def list(self, actor: Principal) -> list[Project]:
        """Kendi projelerin, en son güncellenen önce."""
        ...

    async def get(self, actor: Principal, project_id: UUID) -> Project: ...

    async def create(self, actor: Principal, name: str, instructions: str = "",
                     idempotency_key: str | None = None) -> Project:
        """`idempotency_key`: aynı anahtar ve gövdeyle tekrar yeni proje açmaz, ilkini döner."""
        ...

    async def update(self, actor: Principal, project_id: UUID, *, name: str | None = None,
                     instructions: str | None = None, version: int | None = None) -> Project:
        """Verilen alanlar değişir (sahip ve düzenleyen); talimat yalnızca değiştiyse ve boş değilse yeniden denetlenir.
        `version` güncel değilse 409 `project_conflict`; verilmezse isteğin başında okunan sürüm kullanılır: araya giren
        değişiklik ezilmez."""
        ...

    async def delete(self, actor: Principal, project_id: UUID) -> int:
        """Yalnızca sahip. Proje ve sahibin sohbetleri (iletiler, ekler, resimler) silinir; silinen sohbet sayısı.
        Başkalarının projedeki sohbetleri projesiz kalır."""
        ...


class ProjectPrompts(Protocol):
    """Projenin hazır prompt'ları (PPY): okumak görüntüleme, yazmak düzenleme yetkisi ister (yetmezse 403 `forbidden`);
    projeyi görmeyen (kurum yöneticisi dahil) 404 `project_not_found`, kurumda projeler kapalıysa 403
    `projects_disabled`. Kayıtta koruma denetimi yok (kullanıcı iletisi olarak gönderilince
    geçitte denetlenir). Ad ve metin loglanmaz, denetim kaydına yazılmaz."""

    async def list(self, actor: Principal, project_id: UUID) -> list[ProjectPrompt]:
        """Eklenme sırasıyla."""
        ...

    async def create(self, actor: Principal, project_id: UUID, name: str, body: str) -> ProjectPrompt:
        """`project_prompts_max` dolunca 409 `project_prompt_limit_reached`."""
        ...

    async def update(self, actor: Principal, project_id: UUID, prompt_id: UUID, *, name: str | None = None,
                     body: str | None = None, version: int | None = None) -> ProjectPrompt:
        """Verilen alanlar değişir; bu projede yoksa 404 `project_prompt_not_found`, `version` güncel değilse 409
        `project_conflict`."""
        ...

    async def delete(self, actor: Principal, project_id: UUID, prompt_id: UUID) -> None: ...


class Attachments(Protocol):
    """Sohbet ekleri (ADR-038): metni çıkarılır; ham dosya yalnızca kod çalıştırması için kısa süre (ADR-042)."""

    async def ceiling(self, actor: Principal) -> int:
        """Gövde okunmadan önceki üst sınır (kurumun `chat_attachment_max_bytes`'ı)."""
        ...

    async def upload(self, actor: Principal, raw_filename: str | None, file: BinaryIO, size: int) -> Attachment:
        """Yalnızca metin saklanır."""
        ...

    async def upload_for_sandbox(self, actor: Principal, raw_filename: str | None, file: BinaryIO,
                                 size: int) -> Attachment:
        """Kod çalıştırması açık asistan için: ham dosya da kısa süre (ADR-042)."""
        ...

    async def delete(self, actor: Principal, attachment_id: UUID) -> None: ...


class FeedbackLoop(Protocol):
    """Geri bildirim ve değerlendirme adayları (ADR-036)."""

    async def give(self, actor: Principal, conversation_id: UUID, seq: int, rating: int, reason: str | None,
                   note: str | None, *, share: bool) -> Feedback: ...

    async def withdraw(self, actor: Principal, conversation_id: UUID, seq: int) -> None: ...

    async def for_conversation(self, actor: Principal, conversation_id: UUID) -> dict[int, Feedback]: ...

    async def candidates(self, actor: Principal, assistant_id: UUID) -> list[Candidate]: ...

    async def accept(self, actor: Principal, assistant_id: UUID, candidate_id: UUID,
                     case: EvalCase) -> list[EvalCase]: ...

    async def dismiss(self, actor: Principal, assistant_id: UUID, candidate_id: UUID) -> None: ...


class QuestionInsights(Protocol):
    """Soru konuları ayarı (ADR-033)."""

    async def get(self, actor: Principal) -> QuestionInsightsView: ...

    async def set(self, actor: Principal, *, enabled: bool) -> QuestionInsightsView: ...

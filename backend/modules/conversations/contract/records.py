"""conversations kayıtları (M5): konuşma hedefi ve geçmişi, sohbet eki, geri bildirim ve değerlendirme adayı.
Portal router'ları, gömme, asistan içgörüleri ve kiracı işlemi bunları sözleşmeden kullanır."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from modules.conversations.contract.project_sharing import ProjectAccess, ProjectSharing

# --- konuşma (ADR-032, ADR-037) ---------------------------------------------------------------------------


class TargetKind(StrEnum):
    ASSISTANT = "assistant"
    COLLECTION = "collection"
    GENERAL = "general"


TARGETS = tuple(TargetKind)


@dataclass(frozen=True)
class Target:
    kind: TargetKind
    id: UUID | None                   # general'de yok

    @property
    def ref(self) -> UUID:
        """Asistan ya da koleksiyon hedefinin kimliği; genel asistanın kimliği yoktur (hata)."""
        if self.id is None:
            raise ValueError(f"{self.kind} hedefinin kimliği yok")
        return self.id


GENERAL = Target(TargetKind.GENERAL, None)


@dataclass(frozen=True)
class Conversation:
    id: UUID
    target: Target
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime
    target_name: str | None = None    # listede asistan / koleksiyon adı; genel sohbette her zaman
    project_id: UUID | None = None    # kişisel projenin sohbeti (KPA; yalnızca genel hedef)
    # servis doldurur (PPY): kişinin artık erişemediği projenin sohbetinde kimlik ve ad boş, `project_lost` doğru
    project_name: str | None = None
    project_lost: bool = False


@dataclass(frozen=True)
class StoredMessage:
    seq: int
    role: str
    content: str
    sources: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    created_at: datetime | None = None
    action: dict[str, Any] | None = None        # {"pending": {...}} | {"decision": {"id", "status"}} (ADR-040)
    # teslim edilen dosya kartları (ADR-042); içerik değil
    files: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    # cevabın araç adımları (KAY): sayısı ve cevabın süresi okumada döner; adımların kendisi yalnızca yazarken dolu
    step_count: int | None = None
    steps_ms: int | None = None
    steps: list[dict[str, Any]] | None = None


# --- kişisel proje (KPA, ADR-110) -------------------------------------------------------------------------
# Saklama CHECK'i (göç 0128, 0130); talimatın etkin sınırı kurumun `project_instructions_chars` kısıtı
PROJECT_NAME_MAX, PROJECT_INSTRUCTIONS_MAX = 80, 20_000
# Hazır prompt'un saklama CHECK'i (göç 0130, PPY); metnin etkin sınırı kurumun `chat_message_max_chars` kısıtı
PROJECT_PROMPT_NAME_MAX, PROJECT_PROMPT_BODY_MAX = 80, 100_000


@dataclass(frozen=True)
class Project:
    """Kişisel proje: ad ve kalıcı talimat (kayıtta koruma denetiminden geçmiş, maskeliyse maskeli metin).
    `conversation_count` isteyenin projedeki sohbet sayısı. `access` ve sonrası isteyene göredir; tek yetki kuralı
    doldurur (`domain/project_access.py`)."""
    id: UUID
    name: str
    instructions: str
    conversation_count: int
    created_at: datetime
    updated_at: datetime
    owner_id: UUID
    version: int = 1                      # her yazmada ve paylaşım değişikliğinde artar (sürüm kilidi)
    instructions_by_other: bool = False   # kayıtlı talimatı en son sahibi olmayan biri değiştirdi
    access: ProjectAccess = ProjectAccess.OWNER
    owner_email: str | None = None        # yalnızca başkasının projesinde
    sharing: ProjectSharing | None = None  # paylaşılmamışsa ya da kurumda paylaşım kapalıysa yok
    can_leave: bool = False


@dataclass(frozen=True)
class ProjectInstructions:
    """Bu turda koşuya giden proje talimatı (PPY, ADR-110 Ek 1 madde 6). `shared`: metni çağırandan başkası yazmış
    olabilir, harness kişisel belleği kapatır. Varsayılanı yok: alan gönderilmezse harness paylaşılmamış sayar."""
    text: str
    shared: bool


@dataclass(frozen=True)
class ProjectPrompt:
    """Projenin hazır prompt'u (PPY): kişi seçince yazma kutusuna gelen metin. Sistem istemine girmez."""
    id: UUID
    name: str
    body: str
    created_at: datetime
    updated_at: datetime
    version: int = 1


# --- sohbet eki (ADR-038, ADR-042) ---------------------------------------------------------------------
@dataclass(frozen=True)
class Attachment:
    id: UUID
    filename: str
    doc_type: str
    chars: int
    truncated: bool
    content: str
    conversation_id: UUID | None = None
    message_seq: int | None = None
    created_at: datetime | None = None
    raw_key: str | None = None            # kod çalıştırması için saklanan ham dosya (ADR-042), kısa süreli
    raw_expires_at: datetime | None = None
    image_key: str | None = None          # sohbet resmi (GR): nesne anahtarı; metin yok, yanıtta dönmez

    @property
    def image(self) -> bool | None:
        """Resim eki mi (ad çipinde simge); metin ekinde None."""
        return True if self.image_key else None


# --- geri bildirim (ADR-036) ---------------------------------------------------------------------------
REASONS = ("wrong", "incomplete", "bad_source", "irrelevant", "other")


@dataclass(frozen=True)
class FeedbackInput:
    rating: int                    # +1 / -1
    reason: str | None
    note: str | None
    share: bool


@dataclass(frozen=True)
class Feedback:
    seq: int
    rating: int
    reason: str | None
    note: str | None
    shared: bool
    created_at: datetime | None = None


class CandidateStatus(StrEnum):
    """Değerlendirme adayının durumu (paylaşılmış geri bildirim; paylaşılmamışta aday yok)."""
    PENDING = "pending"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


@dataclass(frozen=True)
class Candidate:
    """Yöneticiye görünen, paylaşılmış geri bildirim (maskeli içerik)."""

    id: UUID
    rating: int
    reason: str | None
    note: str | None
    question: str
    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    status: CandidateStatus = CandidateStatus.PENDING
    created_at: datetime | None = None


@dataclass(frozen=True)
class Satisfaction:
    """Asistan için dönem özeti — yalnızca sayılar."""

    up: int = 0
    down: int = 0
    reasons: dict[str, int] = field(default_factory=dict[str, int])
    pending_candidates: int = 0

    @property
    def total(self) -> int:
        return self.up + self.down


# --- soru konuları (ADR-033) ---------------------------------------------------------------------------
@dataclass(frozen=True)
class QuestionInsightsView:
    enabled: bool
    changed_by: str | None
    changed_at: datetime | None
    retention_days: int
    min_people: int


# --- olay tüketicileri (HS): DBOS iş akışı adları; abone listesi süreçte (portal-api) ------------------------
ON_COLLECTION_DELETED = "conversations.on_collection_deleted"
ON_ASSISTANT_DELETED = "conversations.on_assistant_deleted"
ON_USER_REMOVED = "conversations.on_user_removed"           # platform.user_removed: kişinin sohbet resimleri (GR)
EVENTS_CLASS = "conversations.events"       # DBOS sınıf adı (ADR-096)
WORKFLOW_CLASSES: Mapping[str, str] = {ON_COLLECTION_DELETED: EVENTS_CLASS, ON_ASSISTANT_DELETED: EVENTS_CLASS,
                                       ON_USER_REMOVED: EVENTS_CLASS}


class QuestionSettings(Protocol):
    """Aynı işlemde soru konuları ayarı (ADR-033): kurum özeti açık mı gösterir."""

    async def enabled(self) -> bool: ...

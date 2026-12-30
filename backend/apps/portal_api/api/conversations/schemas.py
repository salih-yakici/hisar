"""conversations router'larının şemaları (M5 adım 3): sohbet girdisi ve cevabı, konuşma geçmişi, ek, geri bildirim,
playground. Asistan / koleksiyon sohbet girdileri bunları genişletir (`schemas.py`, `studio_schemas.py`)."""
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.portal_api.api.conversations.project_schemas import ProjectSharingOut
from apps.portal_api.api.schemas import OutModel
from modules.conversations.contract import (
    PROJECT_INSTRUCTIONS_MAX,
    PROJECT_NAME_MAX,
    PROJECT_PROMPT_BODY_MAX,
    PROJECT_PROMPT_NAME_MAX,
    ActionOutcome,
    ProjectAccess,
    TargetKind,
)

# Portal ileti şema tavanı (GSA): saklama CHECK'i ve agent-service ileti tavanıyla aynı; asıl sınır kurumun
# `chat_message_max_chars` kısıtı (422 `validation_error`). Gömülü pencere `ChatIn` / `ChatMessageIn` ile 4.000'de kalır
PORTAL_CONTENT_MAX = 100_000


class GeneralChatIn(BaseModel):
    """Genel asistan sohbeti (ADR-037): her zaman konuşma geçmişiyle (sunucuda saklanır)."""
    message: str = Field(min_length=1, max_length=PORTAL_CONTENT_MAX)     # asıl sınır kurumdan
    conversation_id: UUID | None = None
    attachment_ids: list[UUID] = Field(default_factory=list[UUID], max_length=10)   # ADR-038; sınır kısıtlardan
    project_id: UUID | None = None    # KPA: yeni sohbet bu kişisel projede (devamda konuşmanın kendi projesi)

    @model_validator(mode="after")
    def _project_only_new(self):
        if self.project_id is not None and self.conversation_id is not None:
            raise ValueError("project_id yalnızca yeni sohbette (conversation_id olmadan)")
        return self


class AttachmentOut(OutModel):
    """Sohbete eklenen dosya (ADR-038): yalnızca ad ve boyut; metin dönmez. Resimde (GR) `image` true, `chars` 0;
    resmin kendisi ve nesne anahtarı hiçbir yanıtta dönmez."""
    id: UUID
    filename: str
    chars: int
    truncated: bool                   # metin konuşma sınırında kırpıldı
    image: bool | None = None         # resim eki (ad çipinde simge); metin ekinde boş


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatIn(BaseModel):
    messages: list[ChatMessageIn] = Field(min_length=1, max_length=20)
    action: "ChatActionIn | None" = None      # gömülü pencere: onay kartındaki karar (ADR-046)


class PortalChatMessageIn(BaseModel):
    """Portalın durumsuz sohbet iletisi (GSA): gömmenin `ChatMessageIn`'inden ayrı; asıl sınır kurumdan."""
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=PORTAL_CONTENT_MAX)


class PortalChatIn(BaseModel):
    """Portal sohbeti (ADR-032): ya konuşma geçmişiyle `{message, conversation_id?}` (sunucuda saklanır; yoksa
    yeni konuşma açılır) ya da durumsuz `{messages}` (taslak deneme; saklanmaz). İkisi birden olmaz."""
    messages: list[PortalChatMessageIn] | None = Field(default=None, min_length=1, max_length=20)
    message: str | None = Field(default=None, min_length=1, max_length=PORTAL_CONTENT_MAX)   # asıl sınır kurumdan
    conversation_id: UUID | None = None
    attachment_ids: list[UUID] = Field(default_factory=list[UUID], max_length=10)   # ADR-038; sınır kısıtlardan
    action: "ChatActionIn | None" = None    # onay kartındaki karar (ADR-040); yalnızca kayıtlı konuşmada

    @model_validator(mode="after")
    def _one_mode(self):
        if (self.messages is None) == (self.message is None):
            raise ValueError("messages ya da message (ikisinden biri) gerekli")
        if self.conversation_id is not None and self.message is None:
            raise ValueError("conversation_id yalnızca message ile")
        if self.attachment_ids and self.message is None and getattr(self, "draft", None) is None:
            raise ValueError("attachment_ids yalnızca message ile (ya da taslak denemesinde)")
        if self.action is not None and self.conversation_id is None:
            raise ValueError("action yalnızca conversation_id ile")
        return self

    def stateless(self) -> list[PortalChatMessageIn]:
        """Durumsuz kipin mesajları: `message` yoksa doğrulayıcı `messages`'ı zorunlu kılar."""
        if self.messages is None:
            raise ValueError("durumsuz sohbette messages gerekli")
        return self.messages


class ChatActionIn(BaseModel):
    id: UUID
    decision: Literal["approve", "reject", "edit", "respond"]
    args: dict[str, Any] | None = None                                  # edit (OT O4)
    message: str | None = Field(default=None, max_length=500)  # respond (OT O4)


class ChatSourceOut(OutModel):
    n: int
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None


class StepFieldsOut(OutModel):
    """Sohbet ve görev adımının ortak alanları. İç içe `steps` her alt sınıfta kendi tipiyle tanımlanır: `list`
    türü değişmez (invariant), alt sınıfta daraltılamaz (DZ5 adım 5, `TaskStepOut`)."""
    tool: str
    arguments: dict[str, Any]
    ok: bool
    error: str | None = None          # başarısızsa: unreachable | tool_error | timeout | failed | rejected (içerik yok)
    pending: bool = False             # yazma önerildi, kullanıcı onayı bekliyor (ADR-040)
    message: str | None = None        # bağlı sistemin hata metni (kısa)
    count: int | None = None          # araç sonucunda tanınan kayıt sayısı
    empty: bool = False               # araç boş sonuç döndü
    dry_run: bool = False             # kuru çalıştırma (önizleme, değerlendirme): dış sisteme gitmedi
    output: str | None = None         # araç sonucu / kod çıktısı (kısaltılmış; yalnızca kullanıcının kendi cevabı)
    link: str | None = None           # auth_required: kullanıcının bağlaması gereken bağlantı (ADR-072)
    duration_ms: int | None = None    # aracın çalışma süresi
    catalog: str | None = None        # bağlı sistemin katalog kartı (okunur ad: GET /mcp/tool-labels)
    title: str | None = None          # sunucunun verdiği araç adı (katalogda etiket yoksa)
    found_titles: list[str] | None = None     # doküman adımı: bulunan dosya adı ve başlıklar


class ChatStepOut(StepFieldsOut):
    steps: list["ChatStepOut"] = Field(default_factory=list["ChatStepOut"])   # alt asistanın adımları (ADR-047)


class ChatFileOut(OutModel):
    """Sandbox'ın teslim ettiği dosya (ADR-042): indirme GET /files/{id}."""
    id: UUID
    name: str
    size: int
    content_type: str


class ChatPendingActionOut(OutModel):
    """Onay kartı (ADR-040)."""
    id: UUID
    connection: str
    tool: str
    arguments: dict[str, Any]
    expires_at: datetime
    via: list[str] = Field(default_factory=list[str])    # öneriyi yapan alt asistan zinciri (ADR-054)
    catalog: str | None = None                       # katalog kartı (okunur ad: GET /mcp/tool-labels)
    title: str | None = None                         # sunucunun verdiği araç adı
    four_eyes: bool = False                          # ikinci kişi onaylar (KK-B): kart istek akışına geçer
    # Önceki denemeye cevap gelmedi, işlem yapılmış olabilir (CY2): yalnız uyarı varken gönderilir
    outcome_unknown_before: bool | None = Field(None, exclude_if=lambda warned: not warned)


class ChatActionOut(OutModel):
    id: UUID
    status: ActionOutcome


class ChatNotFoundOut(OutModel):
    reason: str                       # no_match | no_collections
    collections: list[str]            # aranan koleksiyonlar (kullanıcının zaten erişebildikleri)


class ChatUsageOut(OutModel):
    prompt_tokens: int
    completion_tokens: int


class ChatOut(OutModel):
    answer: str
    sources: list[ChatSourceOut]
    steps: list[ChatStepOut]
    usage: ChatUsageOut | None = None
    duration_ms: int = 0
    not_found: ChatNotFoundOut | None = None
    conversation_id: UUID | None = None   # portal konuşma geçmişine yazıldıysa (ADR-032)
    message_seq: int | None = None        # kayıtlı cevabın sırası; geri bildirim ucu bununla (ADR-036)
    pending_action: ChatPendingActionOut | None = None   # onay bekleyen yazma (ADR-040)
    action: ChatActionOut | None = None                  # bu cevapta uygulanan karar
    files: list[ChatFileOut] = Field(default_factory=list[ChatFileOut])   # kod çalıştırmasının teslim ettiği dosyalar


class ConversationOut(OutModel):
    id: UUID
    target_kind: TargetKind
    target_id: UUID | None            # general'de yok
    target_name: str | None = None    # listede asistan / koleksiyon adı; genelde kurumun adı
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime
    project_id: UUID | None = None    # kişisel projenin sohbeti (KPA); proje dışında ve erişim kalkınca boş
    project_name: str | None = None
    project_lost: bool = False        # projenin paylaşımı kalktı (PPY); silinen projede yanlış


class ConversationMessageOut(OutModel):
    seq: int
    role: str
    content: str
    sources: list[ChatSourceOut]
    created_at: datetime | None
    feedback: "FeedbackOut | None" = None   # kullanıcının bu cevaba kendi geri bildirimi (ADR-036)
    # kullanıcı iletisinin ekleri (ADR-038)
    attachments: list["AttachmentOut"] = Field(default_factory=list["AttachmentOut"])
    pending_action: ChatPendingActionOut | None = None   # cevabın onay kartı (ADR-040)
    action: ChatActionOut | None = None                  # cevabın uyguladığı karar
    files: list[ChatFileOut] = Field(default_factory=list[ChatFileOut])   # cevapla teslim edilen dosyalar (ADR-042)
    # saklanan araç adımları (KAY): sayısı ve cevabın süresi; adımlar `GET …/messages/{seq}/steps`. Saklanmadıysa boş
    step_count: int | None = None
    steps_ms: int | None = None


class ConversationDetailOut(OutModel):
    conversation: ConversationOut
    messages: list[ConversationMessageOut]


class ConversationsDeletedOut(OutModel):
    deleted: int


FeedbackReason = Literal["wrong", "incomplete", "bad_source", "irrelevant", "other"]


class FeedbackIn(BaseModel):
    rating: Literal[1, -1]
    reason: FeedbackReason | None = None
    note: str | None = Field(default=None, max_length=500)
    share: bool = False               # soru + cevap maskeli olarak yöneticiyle paylaşılsın (değerlendirme adayı)


class FeedbackOut(OutModel):
    rating: int
    reason: str | None
    note: str | None
    shared: bool


# İleri başvurular (sınıf aşağıda tanımlı): bu modülde çözülür
for _model in (ChatIn, PortalChatIn, ChatStepOut, ConversationMessageOut):
    _model.model_rebuild()


class QuestionInsightsOut(OutModel):
    enabled: bool
    changed_by: str | None
    changed_at: datetime | None
    retention_days: int               # maskeli soruların saklama süresi
    min_people: int                   # bir konunun görünmesi için en az farklı kişi (k-anonimlik)


class QuestionInsightsIn(BaseModel):
    enabled: bool


class ModelOut(OutModel):
    """Rol → API'de kullanılan ad (models.toml, ADR-026), tür, bağlam ve vektör boyu (inference `ApiModel`, MH).
    Ses ve yeniden sıralama rolü yalnızca katalogda açıksa; reranker yalnızca adı için (genel API'de çağrılmaz)."""
    role: Literal["strong", "medium", "embedding", "stt", "tts", "reranker"]
    name: str
    kind: Literal["chat", "embedding", "transcription", "speech", "rerank"]
    context: int | None = None          # ses modelinde yok
    dimensions: int | None = None       # yalnızca gömme modelinde


class ImageInputSettingIn(BaseModel):
    """Kurumun sohbette resim anahtarı (GR, K4). Kurum ve kişi yalnızca oturumdan (§7.17); başka alan kabul edilmez."""
    model_config = ConfigDict(extra="forbid")
    allowed: bool
    reason: str | None = Field(default=None, max_length=300,
                               description="Denetim kaydındaki gerekçe; boşsa \"kurum ayarı\"")


class ImageInputSettingOut(BaseModel):
    """Kurumun yeni değeri; okuma `GET /tenants/me` `limits.image_input_allowed`."""
    allowed: bool


# --- kişisel projeler (KPA, ADR-110) ----------------------------------------------------------------------
# Şema tavanları saklama CHECK'inden (sözleşme sabiti); asıl talimat sınırı kurumun `project_instructions_chars`'ı
# (422 `validation_error`)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=PROJECT_NAME_MAX)
    instructions: str = Field(default="", max_length=PROJECT_INSTRUCTIONS_MAX)


class ProjectPatchIn(BaseModel):
    """Verilen alanlar değişir (en az biri). `version`: okunan sürüm; güncel değilse 409 `project_conflict`."""
    name: str | None = Field(default=None, min_length=1, max_length=PROJECT_NAME_MAX)
    instructions: str | None = Field(default=None, max_length=PROJECT_INSTRUCTIONS_MAX)
    version: int | None = None

    @model_validator(mode="after")
    def _something(self):
        if self.name is None and self.instructions is None:
            raise ValueError("name ya da instructions gerekli")
        return self


class ProjectOut(OutModel):
    """Kişisel proje. `instructions`: saklanan talimat (kayıtta koruma maskelediyse maskeli metin).
    `conversation_count`: isteyenin projedeki sohbet sayısı. `access`: isteyenin yetkisi. `owner_email` yalnızca
    başkasının projesinde; `sharing` paylaşılmamış projede ve paylaşım kapalıyken yok, yalnızca sayı taşır."""
    id: UUID
    name: str
    instructions: str
    conversation_count: int
    created_at: datetime
    updated_at: datetime
    access: ProjectAccess | None = None
    owner_email: str | None = None
    sharing: ProjectSharingOut | None = None
    can_leave: bool | None = None
    version: int | None = None


class ProjectPromptIn(BaseModel):
    """Hazır prompt (PPY). Metnin asıl sınırı kurumun `chat_message_max_chars`'ı."""
    name: str = Field(min_length=1, max_length=PROJECT_PROMPT_NAME_MAX)
    body: str = Field(min_length=1, max_length=PROJECT_PROMPT_BODY_MAX)


class ProjectPromptPatchIn(BaseModel):
    """Verilen alanlar değişir (en az biri). `version`: okunan sürüm; güncel değilse 409 `project_conflict`."""
    name: str | None = Field(default=None, min_length=1, max_length=PROJECT_PROMPT_NAME_MAX)
    body: str | None = Field(default=None, min_length=1, max_length=PROJECT_PROMPT_BODY_MAX)
    version: int | None = None

    @model_validator(mode="after")
    def _something(self):
        if self.name is None and self.body is None:
            raise ValueError("name ya da body gerekli")
        return self


class ProjectPromptOut(OutModel):
    id: UUID
    name: str
    body: str
    created_at: datetime
    updated_at: datetime
    version: int | None = None

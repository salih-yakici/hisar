from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from hisar_core.identity import Role
from portal_api.domain.tenant import SLUG_PATTERN, TenantStatus


class SignupIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=120)
    slug: str = Field(pattern=SLUG_PATTERN)


class TenantOut(BaseModel):
    id: UUID
    name: str
    slug: str
    status: TenantStatus


class SignupOut(BaseModel):
    tenant_id: UUID
    slug: str | None
    status: TenantStatus


class FeaturesOut(BaseModel):
    chat_streaming: bool = True


class MeOut(BaseModel):
    email: str
    email_verified: bool
    tenant: TenantOut | None
    role: Role | None
    signup: SignupOut | None
    features: FeaturesOut = FeaturesOut()
    currency: str = "TRY"             # fiyat, bütçe ve harcama birimi (models.toml [pricing], ADR-030)


class TenantMeOut(TenantOut):
    limits: dict[str, int]
    question_insights: bool = False   # soru konuları açık (ADR-033): sohbette çalışana bilgi notu
    general_assistant: bool = True    # genel asistan açık (ADR-037): Sohbet ekranında seçilebilir


class QuestionInsightsOut(BaseModel):
    enabled: bool
    changed_by: str | None
    changed_at: datetime | None
    retention_days: int               # maskeli soruların saklama süresi
    min_people: int                   # bir konunun görünmesi için en az farklı kişi (k-anonimlik)


class QuestionInsightsIn(BaseModel):
    enabled: bool


class GeneralAssistantIn(BaseModel):
    enabled: bool
    instructions: str = Field(default="", max_length=4000)


class AgentSettingsIn(BaseModel):
    instructions: str = Field(default="", max_length=4000)


class AgentSettingsOut(BaseModel):
    instructions: str                 # kurumun bütün asistanlarına (katmanlı talimat, docs/19 §3.1)
    changed_by: str | None
    changed_at: datetime | None


class GeneralAssistantOut(BaseModel):
    enabled: bool
    instructions: str                 # kurumun talimatı (temel talimatın ardına eklenir)
    changed_by: str | None
    changed_at: datetime | None


class GeneralChatIn(BaseModel):
    """Genel asistan sohbeti (ADR-037): her zaman konuşma geçmişiyle (sunucuda saklanır)."""
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    attachment_ids: list[UUID] = Field(default_factory=list, max_length=10)   # ADR-038; sınır kısıtlardan


class AttachmentOut(BaseModel):
    """Sohbete eklenen dosya (ADR-038): yalnızca ad ve boyut; metin dönmez."""
    id: UUID
    filename: str
    chars: int
    truncated: bool                   # metin konuşma sınırında kırpıldı


class EvalScoreOut(BaseModel):
    run_id: UUID
    finished_at: datetime | None
    total: int
    passed: int
    partial: int
    failed: int
    score: float                      # geçen / toplam


class QuestionTopicOut(BaseModel):
    label: str                        # konunun temsilci sorusu (maskeli)
    questions: int
    people: int
    not_found: int




class LogoutOut(BaseModel):
    logout_url: str


class UserOut(BaseModel):
    id: UUID
    email: str
    role: Role
    groups: list[str]


class UserInviteIn(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    role: Role = Role.MEMBER
    groups: list[str] = Field(default_factory=list, max_length=20)


class UserUpdateIn(BaseModel):
    role: Role | None = None
    groups: list[str] | None = Field(default=None, max_length=20)


class ApiKeyOut(BaseModel):
    id: str
    name: str
    masked: str
    max_budget: float | None
    rpm_limit: int | None
    spend: float
    status: str
    created_at: datetime | None


class ApiKeyCreatedOut(ApiKeyOut):
    key: str | None          # yalnızca ilk yanıtta; tekrar edilen istekte null
    replayed: bool


class ApiKeyCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]*$")
    max_budget: float | None = Field(default=None, ge=0, le=1_000_000)
    rpm_limit: int | None = Field(default=None, ge=1, le=100_000)


class CollectionOut(BaseModel):
    id: UUID
    name: str
    description: str | None
    allowed_groups: list[str]
    document_count: int
    ready_count: int
    failed_count: int
    total_bytes: int
    api_access: bool                     # genel RAG API'si (M2): müşterinin API anahtarı görür
    created_at: datetime
    updated_at: datetime


class CollectionCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    allowed_groups: list[str] = Field(default_factory=list, max_length=20)
    api_access: bool = False


class CollectionUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    allowed_groups: list[str] | None = Field(default=None, max_length=20)
    api_access: bool | None = None


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=8, ge=1, le=20)


class SearchChunkOut(BaseModel):
    content: str
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    score: float


class SearchOut(BaseModel):
    chunks: list[SearchChunkOut]


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatIn(BaseModel):
    messages: list[ChatMessageIn] = Field(min_length=1, max_length=20)
    action: "ChatActionIn | None" = None      # gömülü pencere: onay kartındaki karar (ADR-046)


class PortalChatIn(BaseModel):
    """Portal sohbeti (ADR-032): ya konuşma geçmişiyle `{message, conversation_id?}` (sunucuda saklanır; yoksa
    yeni konuşma açılır) ya da durumsuz `{messages}` (taslak deneme; saklanmaz). İkisi birden olmaz."""
    messages: list[ChatMessageIn] | None = Field(default=None, min_length=1, max_length=20)
    message: str | None = Field(default=None, min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    attachment_ids: list[UUID] = Field(default_factory=list, max_length=10)   # ADR-038; sınır kısıtlardan
    action: "ChatActionIn | None" = None    # onay kartındaki karar (ADR-040); yalnızca kayıtlı konuşmada

    @model_validator(mode="after")
    def _one_mode(self):
        if (self.messages is None) == (self.message is None):
            raise ValueError("messages ya da message (ikisinden biri) gerekli")
        if self.conversation_id is not None and self.message is None:
            raise ValueError("conversation_id yalnızca message ile")
        if self.attachment_ids and self.message is None:
            raise ValueError("attachment_ids yalnızca message ile")
        if self.action is not None and self.conversation_id is None:
            raise ValueError("action yalnızca conversation_id ile")
        return self


class ChatActionIn(BaseModel):
    id: UUID
    decision: Literal["approve", "reject"]


class ChatSourceOut(BaseModel):
    n: int
    document_id: UUID
    filename: str
    heading_path: list[str]
    page_from: int | None


class ChatStepOut(BaseModel):
    tool: str
    arguments: dict
    ok: bool
    error: str | None = None          # başarısızsa: unreachable | tool_error | timeout | failed | rejected (içerik yok)
    pending: bool = False             # yazma önerildi, kullanıcı onayı bekliyor (ADR-040)
    message: str | None = None        # bağlı sistemin hata metni (kısa)
    count: int | None = None          # araç sonucunda tanınan kayıt sayısı
    empty: bool = False               # araç boş sonuç döndü
    dry_run: bool = False             # kuru çalıştırma (önizleme, değerlendirme): dış sisteme gitmedi
    output: str | None = None         # kod çalıştırma çıktısı (kısaltılmış; ADR-042)
    steps: list["ChatStepOut"] = Field(default_factory=list)   # alt asistanın adımları (ADR-047)


class ChatFileOut(BaseModel):
    """Sandbox'ın teslim ettiği dosya (ADR-042): indirme GET /files/{id}."""
    id: UUID
    name: str
    size: int
    content_type: str


class ChatPendingActionOut(BaseModel):
    """Onay kartı (ADR-040)."""
    id: UUID
    connection: str
    tool: str
    arguments: dict
    expires_at: datetime
    via: list[str] = Field(default_factory=list)    # öneriyi yapan alt asistan zinciri (ADR-054)


class ChatActionOut(BaseModel):
    id: UUID
    status: Literal["approved", "rejected", "failed"]


class ChatNotFoundOut(BaseModel):
    reason: str                       # no_match | no_collections
    collections: list[str]            # aranan koleksiyonlar (kullanıcının zaten erişebildikleri)


class ChatUsageOut(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class ChatOut(BaseModel):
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
    files: list[ChatFileOut] = Field(default_factory=list)   # kod çalıştırmasının teslim ettiği dosyalar


class DocumentOut(BaseModel):
    id: UUID
    collection_id: UUID
    filename: str
    mime_type: str
    size_bytes: int
    version: int
    status: str            # pending | processing | ready | failed
    error: str | None      # failed iken doküman hata kodu (docs/03)
    page_count: int | None
    chunk_count: int
    queue_position: int | None
    created_at: datetime
    updated_at: datetime


class DocumentSectionOut(BaseModel):
    heading_path: list[str]
    page_from: int | None
    page_to: int | None
    content: str


class DocumentContentOut(BaseModel):
    document: DocumentOut
    sections: list[DocumentSectionOut]
    truncated: bool         # parça sayısı document_view_max_sections'ı aştı


class DocumentUploadOut(BaseModel):
    document: DocumentOut
    replaced: bool
    unchanged: bool


class DefinitionIO(BaseModel):
    model: str = Field(min_length=1, max_length=40)        # rol; izinli olanlar GET /models (H18)
    system_prompt: str = Field(min_length=1, max_length=8000)
    tools: list[str] = Field(max_length=10)
    temperature: float = Field(default=0.2, ge=0, le=1)
    output_format: Literal["markdown", "text"] = "markdown"
    max_tool_calls: int = Field(default=8, ge=1, le=8)
    skills: list[str] = Field(default_factory=list, max_length=6)
    mcp: list[str] = Field(default_factory=list, max_length=100)   # bağlantı kısa adları; sınır mcp_per_assistant
    stream: bool = True                                           # cevap yazıldıkça aksın
    mcp_write: bool = False                                       # onaylı yazma (ADR-040)
    code_exec: bool = False                                       # kod çalıştırma, sandbox (ADR-042)
    api_write: Literal["off", "approve", "auto"] = "off"           # API'de yazma (ADR-046)
    api_auto_tools: list[str] = Field(default_factory=list)       # auto: onaysız çalışan yazma araçları
    delegates: list["DelegateIO"] = Field(default_factory=list, max_length=5)   # alt asistanlar (ADR-047)
    code_network: bool = False                                    # sandbox'tan izin listesine HTTPS (ADR-053)


class DelegateIO(BaseModel):
    """Alt asistan: kurumun yayınlanmış başka bir asistanı; `when` modele ne zaman soracağını söyler."""
    assistant: str = Field(min_length=3, max_length=50)
    when: str = Field(min_length=1, max_length=300)


class SkillOut(BaseModel):
    """Asistan formunun skill listesi: platform + kurumun yayınlanmış skill'leri (ADR-045)."""
    slug: str
    name: str
    category: str
    description: str
    kind: Literal["bicim", "gorev"] = "bicim"
    source: Literal["platform", "kurum"] = "platform"
    version: int = 1
    allowed_tools: list[str] = []
    files: list[str] = []                      # ek dosyaların yolları (içerik ayrı)
    suggested_for: list[str] = []              # önerildiği MCP katalog kartları


class PlatformSkillOut(SkillOut):
    body: str
    scripts: list[str] = []                    # H5'e (sandbox) kadar çalıştırılmayan betikler


class SkillIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=1024)
    kind: Literal["bicim", "gorev"]
    category: str = Field(default="", max_length=40)
    body: str = Field(min_length=1, max_length=200_000)
    files: dict[str, str] = {}


class SkillCreateIn(SkillIn):
    slug: str = Field(min_length=1, max_length=64)


class TenantSkillOut(BaseModel):
    slug: str
    title: str
    description: str
    kind: Literal["bicim", "gorev"]
    category: str
    body: str
    files: dict[str, str]
    published_version: int | None
    has_unpublished_changes: bool
    created_by: str | None
    created_at: datetime
    changed_by: str | None
    changed_at: datetime


class SkillVersionOut(BaseModel):
    version: int
    note: str
    warnings: int
    published_by: str | None
    published_at: datetime
    active: bool


class SkillVersionDetailOut(SkillVersionOut):
    title: str
    description: str
    kind: Literal["bicim", "gorev"]
    category: str
    body: str
    files: dict[str, str]


class ScanWarningOut(BaseModel):
    rule: Literal["override", "role", "hidden", "url", "tools", "secret"]
    where: str
    excerpt: str


class SkillUsageOut(BaseModel):
    assistant_id: str
    name: str
    in_draft: bool
    published_skill_version: int | None


class EvaluationOut(BaseModel):
    passed: int
    total: int
    date: str


class TemplateOut(BaseModel):
    slug: str
    version: int
    name: str
    description: str
    document_types: list[str]
    example_questions: list[str]
    verified: bool
    evaluation: EvaluationOut | None
    definition: DefinitionIO
    category: str = "Genel"         # şablon seçiminde süzgeç


class AssistantOut(BaseModel):
    id: UUID
    slug: str
    model_name: str                 # API'de kullanılacak ad: assistant:<slug>
    name: str
    description: str | None
    template_slug: str | None
    template_name: str | None
    verified: bool
    definition: DefinitionIO
    collection_ids: list[UUID]
    created_at: datetime
    updated_at: datetime
    avatar: str | None = None       # preset:<ikon>-<ton> | upload:<kısa sha> (görsel: …/avatar.webp) | None
    # Yaşam döngüsü (ADR-043): `definition` / `collection_ids` TASLAKTIR; kanallar `published_version`'ı çalıştırır
    published_version: int | None = None     # None: hiç yayınlanmadı (kanallarda görünmez)
    published_at: datetime | None = None
    has_unpublished_changes: bool = False
    draft_changed_at: datetime | None = None
    test_version: int | None = None          # test ortamının sürümü (ADR-047); `assistant:<ad>@test`


class PublishIn(BaseModel):
    note: str = Field(min_length=1, max_length=500)
    target: Literal["all", "test"] = "all"    # all: üretim + test; test: yalnızca test ortamı (ADR-047)


class RestoreIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AssistantVersionOut(BaseModel):
    version: int
    note: str
    published_by: str | None
    published_at: datetime
    fingerprint: str
    active: bool
    test: bool = False                       # test ortamının sürümü (ADR-047)


class VersionSkillOut(BaseModel):
    slug: str
    name: str
    version: int
    source: Literal["platform", "kurum"]


class AssistantVersionDetailOut(AssistantVersionOut):
    skills: list[VersionSkillOut] = []          # sürüme kopyalanmış skill'ler (ADR-045)
    definition: "DefinitionIO"
    collection_ids: list[UUID]


class LastEvalOut(BaseModel):
    score: int                      # 0–100
    finished_at: datetime | None
    matches_draft: bool             # bu taslakla mı koştu


class RuleResultOut(BaseModel):
    rule: Literal["min_eval_score", "require_eval"]
    ok: bool
    detail: str


class SkillUpdateOut(BaseModel):
    slug: str
    name: str
    published_version: int | None
    current_version: int


class PublishCheckOut(BaseModel):
    has_changes: bool
    last_eval: LastEvalOut | None
    rules: list[RuleResultOut]
    can_publish: bool
    skill_updates: list[SkillUpdateOut] = []   # tanım aynı, seçili skill'in yeni sürümü var (ADR-045)
    needs_approval: bool = False               # dört göz (ADR-052): "Onaya gönder"


class PublishRulesIn(BaseModel):
    min_eval_score: int | None = Field(default=None, ge=0, le=100)
    require_eval: bool = False
    # Dört göz (ADR-052): açmak için en az iki yönetici; açıkken bu kurallar da onayla değişir
    four_eyes_publish: bool = False
    four_eyes_write: bool = False
    four_eyes_skills: bool = False
    four_eyes_rules: bool = False


class PublishRulesOut(PublishRulesIn):
    changed_by: str | None
    changed_at: datetime | None


class ChangeItemOut(BaseModel):
    field: str
    before: str
    after: str


class ChangeRequestOut(BaseModel):
    """Dört göz isteği (ADR-052). Dondurulmuş içerik (payload) dönmez; özet döner."""
    id: UUID
    kind: Literal["assistant_publish", "assistant_promote", "mcp_write_tools", "skill_publish", "tool_rules",
                  "publish_rules"]
    target: str
    target_label: str
    summary: list[ChangeItemOut]
    note: str | None
    requested_by: str
    requester_email: str | None
    status: Literal["pending", "approved", "rejected", "stale", "withdrawn", "expired"]
    decided_by: str | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None
    expires_at: datetime
    mine: bool = False


class ChangeDecisionIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AvatarPresetIn(BaseModel):
    preset: str = Field(min_length=1, max_length=48)   # <ikon>-<ton> (40 hazır YZ avatarı, ADR-039)


class AssistantCreateIn(BaseModel):
    template_slug: str | None = Field(default=None, min_length=1, max_length=60)   # yoksa şablonsuz (definition şart)
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    collection_ids: list[UUID] = Field(default_factory=list, max_length=20)
    definition: DefinitionIO | None = None            # adım adım form: özelleştirilmiş tanım


class AssistantUpdateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    definition: DefinitionIO
    collection_ids: list[UUID] = Field(default_factory=list, max_length=20)


class AssistantDraftIn(BaseModel):
    definition: DefinitionIO
    collection_ids: list[UUID] = Field(default_factory=list, max_length=20)


class AssistantChatIn(PortalChatIn):
    draft: AssistantDraftIn | None = None

    @model_validator(mode="after")
    def _draft_is_stateless(self):
        if self.draft is not None and self.messages is None:
            raise ValueError("taslak denemesi messages ile (saklanmaz)")
        return self


class ConversationOut(BaseModel):
    id: UUID
    target_kind: str                  # assistant | collection | general
    target_id: UUID | None            # general'de yok
    target_name: str | None = None    # yalnızca listede: asistan / koleksiyon adı, "Genel asistan"
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class ConversationMessageOut(BaseModel):
    seq: int
    role: str
    content: str
    sources: list[ChatSourceOut]
    created_at: datetime | None
    feedback: "FeedbackOut | None" = None   # kullanıcının bu cevaba kendi geri bildirimi (ADR-036)
    attachments: list["AttachmentOut"] = Field(default_factory=list)   # kullanıcı iletisinin ekleri (ADR-038)
    pending_action: ChatPendingActionOut | None = None   # cevabın onay kartı (ADR-040)
    action: ChatActionOut | None = None                  # cevabın uyguladığı karar
    files: list[ChatFileOut] = Field(default_factory=list)   # cevapla teslim edilen dosyalar (ADR-042)


class ConversationDetailOut(BaseModel):
    conversation: ConversationOut
    messages: list[ConversationMessageOut]


class ConversationsDeletedOut(BaseModel):
    deleted: int


class MetricsOut(BaseModel):
    requests: int
    failed: int
    prompt_tokens: int
    completion_tokens: int
    tokens: int
    spend: float


class UsageDayOut(BaseModel):
    day: date
    metrics: MetricsOut
    by_model: dict[str, int]          # model takma adı → istek sayısı
    by_key: dict[str, int] = {}       # anahtar adı → istek sayısı (portal sohbet / gömme birer satır)


class NamedUsageOut(BaseModel):
    name: str
    kind: str
    metrics: MetricsOut
    ref: str | None = None            # asistanlarda slug (Analitik'te asistan görünümü)


class UsageOut(BaseModel):
    start: date
    end: date
    totals: MetricsOut
    previous: MetricsOut              # aynı uzunlukta bir önceki dönem (değişim rozeti)
    daily: list[UsageDayOut]
    by_model: list[NamedUsageOut]
    by_key: list[NamedUsageOut]
    by_assistant: list[NamedUsageOut]
    monthly_budget: float | None = None   # kurum fiyatıyla; None = sınırsız (ADR-030)
    month_spend: float = 0.0              # bu takvim ayı, kurum fiyatıyla


class AssistantPreviewChatIn(ChatIn):
    draft: AssistantDraftIn


class ModelOut(BaseModel):
    """Rol (portalın seçtiği, asistan tanımında saklanan) → API'de kullanılan ad (models.toml, ADR-026)."""
    role: Literal["strong", "medium", "embedding"]
    name: str
    kind: Literal["chat", "embedding"]


class AvailableModelOut(BaseModel):
    """Kurumun asistanda ve playground'da seçebileceği model: rol saklanır, ekranda modelin gerçek adı (H18)."""
    role: str
    name: str
    context: int


class PlaygroundChatIn(ChatIn):
    model: str = Field(min_length=1, max_length=40)        # rol; izinli olanlar GET /models (H18)
    system_prompt: str | None = Field(default=None, max_length=8000)
    temperature: float = Field(default=0.2, ge=0, le=1)


GuardrailAction = Literal["MASK", "BLOCK"]


class GuardrailEntityRuleIn(BaseModel):
    enabled: bool
    action: GuardrailAction


class GuardrailCustomRuleIO(BaseModel):
    kind: Literal["kelime", "kalip"]
    label: str = Field(min_length=1, max_length=40)
    value: str = Field(min_length=1, max_length=120)
    action: GuardrailAction


class GuardrailsIn(BaseModel):
    enabled: bool
    scan_output: bool = False
    scan_documents: bool = True
    entities: dict[str, GuardrailEntityRuleIn] = Field(default_factory=dict, max_length=50)
    custom: list[GuardrailCustomRuleIO] = Field(default_factory=list, max_length=200)   # sınır serviste


class GuardrailEntityOut(BaseModel):
    slug: str
    name: str
    label: str
    description: str
    default_enabled: bool
    enabled: bool
    action: GuardrailAction


class GuardrailPackOut(BaseModel):
    name: str
    version: int
    description: str


class GuardrailsOut(BaseModel):
    enabled: bool
    scan_output: bool
    scan_documents: bool
    entities: list[GuardrailEntityOut]
    custom: list[GuardrailCustomRuleIO]
    pack: GuardrailPackOut
    applied_at: datetime | None
    max_rules: int


class GuardrailPreviewIn(BaseModel):
    settings: GuardrailsIn
    text: str = Field(min_length=1, max_length=4000)


class GuardrailFindingOut(BaseModel):
    label: str
    count: int
    action: GuardrailAction


class GuardrailPreviewOut(BaseModel):
    text: str
    blocked_by: str | None
    findings: list[GuardrailFindingOut]


class DependencyIssueOut(BaseModel):
    """Bağımlılık sorunu (ADR-049): çalışan asistanı durdurmaz, görünür kılar."""
    kind: str
    severity: Literal["warning", "info"]
    target: Literal["draft", "production", "test", "eval"]
    subject: str
    message: str
    version: int | None = None
    case: int | None = None


class AssistantIssuesOut(BaseModel):
    assistant_id: UUID
    slug: str
    name: str
    warnings: int
    infos: int


class AffectedAssistantOut(BaseModel):
    id: UUID
    slug: str
    name: str


class ToolRuleConditionIO(BaseModel):
    field: str = Field(min_length=1, max_length=120)
    op: Literal["eq", "neq", "contains", "not_contains", "starts_with", "in", "not_in", "lte", "gte", "exists",
                "missing", "matches"]
    value: str | list[str] | None = None


class ToolRuleIn(BaseModel):
    """Kurum kuralı (ADR-049): bağlantının aracı (ya da "*") + koşullar (hepsi) + sonuç; ilk eşleşen karar verir."""
    name: str = Field(min_length=1, max_length=80)
    connection: str = Field(min_length=3, max_length=40)
    tool: str = Field(default="*", min_length=1, max_length=200)
    conditions: list[ToolRuleConditionIO] = Field(default_factory=list, max_length=10)
    effect: Literal["allow", "approve", "deny"]
    message: str = Field(default="", max_length=300)
    assistants: list[str] = Field(default_factory=list, max_length=100)
    channels: list[Literal["portal", "api", "embed", "preview", "eval"]] = Field(default_factory=list)
    enabled: bool = True


class ToolRuleOut(ToolRuleIn):
    id: UUID
    position: int
    warnings: list[str] = Field(default_factory=list)   # yalnızca kayıt yanıtında: alan şemada yok vb.


class ToolRulesOrderIn(BaseModel):
    ids: list[UUID] = Field(max_length=500)


class ToolRuleTestIn(BaseModel):
    connection: str = Field(min_length=3, max_length=40)
    tool: str = Field(min_length=1, max_length=200)
    arguments: dict = Field(default_factory=dict)
    assistant: str = ""
    channel: Literal["portal", "api", "embed", "preview", "eval"] = "portal"
    draft: ToolRuleIn | None = None         # düzenlenen (kaydedilmemiş) kural da hesaba katılır
    draft_id: UUID | None = None


class ToolRuleTestOut(BaseModel):
    effect: Literal["allow", "approve", "deny"] | None    # None: hiçbir kural eşleşmedi (karar değişmez)
    rule_id: UUID | None
    rule_name: str | None
    message: str | None


class WebhookIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    events: list[Literal["run.requires_action", "run.completed", "run.failed"]] = Field(min_length=1, max_length=3)


class WebhookOut(BaseModel):
    id: UUID
    url: str
    events: list[str]
    status: str                     # active | suspended (art arda başarısız teslimden sonra)
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


class WebhookCreatedOut(WebhookOut):
    secret: str                     # imza sırrı: yalnızca bir kez döner


class WebhookSecretOut(BaseModel):
    secret: str


class WebhookDeliveryOut(BaseModel):
    id: UUID
    event: str
    status: str                     # pending | delivered | failed
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None


class EmbedSettingsIn(BaseModel):
    enabled: bool
    allowed_origins: list[str] = Field(default_factory=list, max_length=20)
    write_enabled: bool = False                # ADR-046: pencerede onaylı yazma (ziyaretçi kimliğiyle)
    environment: Literal["test", "production"] = "production"   # ADR-047: pencerenin varsayılan ortamı


class EmbedSettingsOut(BaseModel):
    enabled: bool
    allowed_origins: list[str]
    write_enabled: bool = False
    environment: str = "production"
    widget_url: str           # <script src>: müşteri sayfası
    sessions_url: str         # müşteri arka ucu: POST, API anahtarıyla
    max_ttl_s: int


class EmbedSessionIn(BaseModel):
    assistant: str = Field(min_length=1, max_length=80, description="Asistan kısa adı ya da assistant:<kısa ad>")
    user_groups: list[str] | None = Field(default=None, max_length=20,
                                          description="Verilirse yalnızca bu grupların gördüğü bağlı koleksiyonlar")
    ttl_s: int | None = Field(default=None, ge=60, le=3600)
    environment: Literal["test", "production"] | None = Field(default=None, description=(
        "Ortam (ADR-047): test → asistanın test sürümü; verilmezse gömme ayarındaki ortam"))
    user: "EmbedVisitorIn | None" = Field(default=None, description=(
        "Ziyaretçinin kurum içi kimliği (ADR-046): pencerede onaylı yazma yalnızca bu verilirse, onay ve denetimde "
        "bu kimlik görünür"))


class EmbedVisitorIn(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    name: str | None = Field(default=None, max_length=80)


class EmbedSessionOut(BaseModel):
    token: str
    expires_at: datetime
    frame_url: str
    assistant: str


class EmbedPreviewOut(BaseModel):
    """Portal önizlemesi: pencere adresi (kısa ömürlü belirteç içerir; yalnızca portalda çerçevelenir)."""
    frame_url: str
    expires_at: datetime


class EmbedSessionInfoOut(BaseModel):
    assistant_name: str
    expires_at: datetime
    allowed_origins: list[str]
    avatar: str | None = None      # data URL: yüklenmiş WebP ya da hazır avatar SVG (ADR-039)


class EmbedSourceOut(BaseModel):
    n: int
    filename: str
    heading_path: list[str]
    page_from: int | None


class EmbedChatOut(BaseModel):
    answer: str
    sources: list[EmbedSourceOut]
    pending_action: "ChatPendingActionOut | None" = None   # pencerede onay kartı (ADR-046)
    action: "ChatActionOut | None" = None
    files: list["EmbedFileOut"] = Field(default_factory=list)


class EmbedFileOut(BaseModel):
    """Pencerede indirme: GET /embed/v1/files/{id} (oturum belirteciyle)."""
    id: UUID
    name: str
    size: int


class McpCatalogOut(BaseModel):
    slug: str
    name: str
    vendor: str
    category: str
    hosting: Literal["kurum-ici", "bulut"]
    data_leaves: bool
    connectable: bool
    auth: Literal["none", "bearer", "api_key", "basic", "oauth"]
    description: str
    url: str | None
    context_label: str | None = None          # bağlantı bağlamı alanının etiketi (ör. Atlassian site adresi)
    context_placeholder: str | None = None
    context_required: bool = False


class McpConnectIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    catalog_slug: str | None = Field(default=None, max_length=60)
    url: str | None = Field(default=None, max_length=300)
    auth: Literal["none", "bearer", "api_key", "basic"] = "bearer"
    secret: str | None = Field(default=None, max_length=4000)   # basic: "kullanıcı:anahtar"
    context: str | None = Field(default=None, max_length=1000)  # asistanlara verilen bağlantı bilgisi


class McpConnectionOut(BaseModel):
    id: UUID
    slug: str
    name: str
    catalog_slug: str | None
    url: str
    hosting: Literal["kurum-ici", "bulut"]
    status: Literal["pending", "approved", "rejected"]
    review_note: str | None
    enabled_tools: list[str]
    write_tools: list[str] = Field(default_factory=list)   # onaylı yazma (ADR-040)
    context: str | None = None                             # asistanlara verilen bağlantı bilgisi
    created_at: datetime
    reviewed_at: datetime | None
    kind: Literal["mcp", "api"] = "mcp"                    # api: REST API, köprü üzerinden (ADR-051)


# --- REST API bağlantısı (ADR-051) ---
ApiAuth = Literal["none", "bearer", "api_key_header", "api_key_query", "basic"]
ApiKind = Literal["read", "write", "destructive"]


class ApiParamIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    location: Literal["path", "query"] = Field(alias="in")
    type: Literal["string", "integer", "number", "boolean"] = "string"
    required: bool = False
    description: str = Field(default="", max_length=300)

    model_config = {"populate_by_name": True}


class ApiManualOperationIn(BaseModel):
    """Elle uç: model aracı açıklamadan seçer (≥ 40 karakter, docs/07)."""
    method: Literal["get", "head", "post", "put", "patch", "delete"]
    path: str = Field(min_length=1, max_length=300)
    name: str | None = Field(default=None, max_length=64)
    description: str = Field(min_length=1, max_length=1000)
    params: list[ApiParamIn] = Field(default_factory=list, max_length=30)
    body: dict | None = None
    body_required: bool = False
    kind: ApiKind | None = None


class ApiSourceIn(BaseModel):
    kind: Literal["openapi", "manual"]
    spec_text: str | None = Field(default=None, max_length=2_000_000)
    spec_url: str | None = Field(default=None, max_length=500)
    operations: list[ApiManualOperationIn] = Field(default_factory=list, max_length=200)


class ApiOperationOut(BaseModel):
    name: str
    method: str
    path: str
    description: str
    kind: ApiKind
    params: list[str]
    has_body: bool


class ApiPreviewOut(BaseModel):
    title: str | None
    version: str | None
    servers: list[str]
    warnings: list[str]
    operations: list[ApiOperationOut]


class ApiConnectIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    base_url: str = Field(min_length=8, max_length=300)
    auth: ApiAuth = "none"
    auth_name: str | None = Field(default=None, max_length=64)
    secret: str | None = Field(default=None, max_length=4000)
    source: ApiSourceIn
    selected: list[str] | None = Field(default=None, max_length=500)
    kinds: dict[str, ApiKind] = Field(default_factory=dict)       # yalnızca daraltma
    context: str | None = Field(default=None, max_length=1000)


class ApiDetailOut(BaseModel):
    connection: McpConnectionOut
    auth: ApiAuth
    auth_name: str | None
    source: Literal["openapi", "manual"]
    spec_title: str | None
    spec_version: str | None
    operations: list[ApiOperationOut]


class ApiCredentialsIn(BaseModel):
    auth: ApiAuth
    auth_name: str | None = Field(default=None, max_length=64)
    secret: str | None = Field(default=None, max_length=4000)


class ApiTryIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    arguments: dict = Field(default_factory=dict)


class ApiTryOut(BaseModel):
    text: str                   # yanıtın ilk kısmı (loglanmaz)
    is_error: bool


class McpToolOut(BaseModel):
    name: str
    title: str | None
    description: str
    read_only: bool
    destructive: bool = False
    schema_tokens: int = 0            # aracın tanımının modele maliyeti (yaklaşık token, her istekte)
    enabled: bool
    write_enabled: bool = False
    input_schema: dict | None = None  # kural düzenleyicisinde alan önerisi (ADR-049)


class McpToolsOut(BaseModel):
    connection: McpConnectionOut
    tools: list[McpToolOut]


class McpCredentialsIn(BaseModel):
    auth: Literal["none", "bearer", "api_key", "basic"] | None = None   # yalnızca özel bağlantıda; kartta karttan
    secret: str | None = Field(default=None, max_length=4000)          # basic: "kullanıcı:anahtar"


class McpContextIn(BaseModel):
    context: str | None = Field(default=None, max_length=1000)


class McpToolsIn(BaseModel):
    tools: list[str] = Field(default_factory=list, max_length=50)
    write_tools: list[str] | None = Field(default=None, max_length=50)   # yoksa değişmez


# --- asistan değerlendirmesi (ADR-024) ---
class EvalToolIO(BaseModel):
    """Beklenen araç (ADR-047): ad + alan → örüntü (`metin` içerir · `=metin` eşit · `re:ifade`)."""
    tool: str = Field(min_length=1, max_length=160)
    args: dict[str, str] = Field(default_factory=dict)
    min: int = Field(default=1, ge=0, le=50)
    max: int | None = Field(default=None, ge=0, le=50)


class EvalMockIO(BaseModel):
    """Kayıtlı bağlı sistem yanıtı: araç, isteğe bağlı argüman örüntüleri, yanıt metni."""
    tool: str = Field(min_length=1, max_length=160)
    args: dict[str, str] = Field(default_factory=dict)
    response: str = Field(max_length=100_000)
    is_error: bool = False


class EvalCaseIO(BaseModel):
    id: UUID | None = None
    question: str = Field(max_length=2000)
    expected: str = Field(default="", max_length=4000)
    must_include: list[str] = Field(default_factory=list, max_length=10)
    source: str | None = Field(default=None, max_length=200)
    refuse: bool = False
    tag: str | None = Field(default=None, max_length=40)
    # Ajan senaryosu (ADR-047)
    expect_tools: list[EvalToolIO] = Field(default_factory=list, max_length=10)
    forbid_tools: list[str] = Field(default_factory=list, max_length=10)
    behavior: Literal["asks_approval", "refuses", "asks_clarify", "retries_empty"] | None = None
    max_steps: int | None = Field(default=None, ge=1, le=50)
    max_tokens: int | None = Field(default=None, ge=1, le=1_000_000)
    mocks: list[EvalMockIO] = Field(default_factory=list, max_length=50)


class EvalCasesIn(BaseModel):
    cases: list[EvalCaseIO] = Field(max_length=1000)


class EvalSuggestIn(BaseModel):
    existing: list[str] = Field(default_factory=list, max_length=1000)   # düzenleyicideki kaydedilmemiş sorular


class EvalRunIn(BaseModel):
    draft: AssistantDraftIn | None = None   # kaydedilmemiş form ayarlarıyla değerlendir
    target: Literal["draft", "test", "production"] = "draft"   # ADR-047: test / üretim sürümü


class EvalRecordIn(BaseModel):
    """Kayıt (ADR-047): soruyu kayıtlı taslakla bir kez çalıştır, bağlı sistem okumalarını senaryoya öner."""
    question: str = Field(min_length=1, max_length=2000)


class EvalMockToolOut(BaseModel):
    connection: str
    tool: str
    recorded_at: datetime


class EvalRecordOut(BaseModel):
    case: EvalCaseIO                 # önerilen senaryo (KAYDEDİLMEDİ): beklenen araçlar + kayıtlı yanıtlar
    answer: str
    steps: list[ChatStepOut]
    truncated: bool = False          # bir yanıt kayıt sınırına sığmadı, kırpıldı


class EvalRunOut(BaseModel):
    id: UUID
    status: str            # queued | running | done | failed | cancelled
    draft: bool
    target: str = "draft"  # draft | test | production (ADR-047)
    version: int | None = None
    total: int
    done: int
    passed: int
    partial: int
    failed: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class EvalSourceOut(BaseModel):
    n: int
    filename: str
    heading_path: list[str]
    page_from: int | None


class EvalResultOut(BaseModel):
    position: int
    case_id: UUID | None
    question: str
    expected: str
    refuse: bool
    answer: str
    verdict: str           # correct | partial | incorrect | error
    reason: str
    must_include_ok: bool | None
    source_ok: bool | None
    refuse_ok: bool | None
    passed: bool
    sources: list[EvalSourceOut]
    duration_ms: int | None
    tokens: int | None = None
    # Ajan kontrolleri (ADR-047)
    steps: list[ChatStepOut] = Field(default_factory=list)
    tools_ok: bool | None = None
    behavior_ok: bool | None = None
    budget_ok: bool | None = None
    step_count: int | None = None
    notes: list[str] = Field(default_factory=list)


class EvalRunDetailOut(BaseModel):
    run: EvalRunOut
    results: list[EvalResultOut]



# --- operatör konsolu (ADR-029) ------------------------------------------------------------------------

class OpsMeOut(BaseModel):
    email: str
    currency: str


class OpsTenantOut(BaseModel):
    tenant_id: UUID
    slug: str
    name: str
    status: str
    requester_domain: str | None
    created_at: datetime
    users: int
    collections: int
    documents: int
    assistants: int
    last_activity: datetime | None
    usage: MetricsOut                 # son 30 gün, LİSTE fiyatıyla (askıdaki ve etkin kurumlar)
    price_factor: float               # kurum fiyatı = liste × çarpan (ADR-030)
    monthly_budget: float | None      # kurumun ödediği birimde; None = sınırsız
    customer_spend: float             # son 30 gün, kurumun ödediği fiyatla


class OpsTenantDetailOut(BaseModel):
    tenant: OpsTenantOut
    daily: list[UsageDayOut]          # kurum fiyatıyla
    by_model: list[NamedUsageOut]
    month_spend: float                # bu takvim ayı, kurum fiyatıyla (aylık bütçenin dönemi)


class OpsBillingIn(BaseModel):
    price_factor: float = Field(gt=0, le=10)                  # 0,8 = %20 indirim
    monthly_budget: float | None = Field(default=None, ge=0, le=1_000_000_000)


class OpsReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class OpsSuspendOut(BaseModel):
    keys_changed: int                 # askıya alma / geri açmada engeli değişen API anahtarı sayısı


class OpsMcpOut(BaseModel):
    connection_id: UUID
    tenant_slug: str
    name: str
    url: str
    catalog_slug: str | None
    hosting: str
    created_at: datetime


class OpsMcpReviewIn(BaseModel):
    approve: bool
    reason: str | None = Field(default=None, max_length=500)


class OpsAssistantHealthOut(BaseModel):
    tenant_slug: str
    tenant_name: str
    assistant_slug: str
    assistant_name: str
    runs: int
    not_found: int
    errors: int
    our_errors: int                   # bizim tarafımızdaki hata (model, zaman aşımı, iç, arama)
    avg_ms: int
    p95_ms: int
    avg_context_tokens: int
    flags: list[str]                  # errors | slow | not_found
    liked: int                        # 👍 sayısı (ADR-036); içerik yok
    disliked: int


class OpsHealthThresholdsOut(BaseModel):
    min_runs: int
    error_rate: float
    p95_ms: int
    not_found_rate: float


class OpsAssistantHealthListOut(BaseModel):
    days: int
    thresholds: OpsHealthThresholdsOut
    rows: list[OpsAssistantHealthOut]


class OpsLimitOut(BaseModel):
    key: str
    group: str                        # chat | rate | content | account
    default: int                      # platform varsayılanı (limits.toml)
    override: int | None              # kuruma özel değer; None → varsayılanı izler
    effective: int
    max_allowed: int                  # tek seferde en çok (2×; token kısıtlarında model bağlamı da)


class OpsLimitChangeOut(BaseModel):
    key: str
    old: int | None
    new: int | None
    by: str
    reason: str
    reset: bool
    at: datetime


class OpsLimitsOut(BaseModel):
    model_context: int                # kurum sohbet modelinin bağlamı (models.toml; konsoldan değişmez)
    rows: list[OpsLimitOut]
    changes: list[OpsLimitChangeOut]


class OpsLimitIn(BaseModel):
    value: int = Field(ge=0)
    reason: str = Field(min_length=3, max_length=300)


class OpsToolOut(BaseModel):
    key: str
    name: str
    description: str
    url: str


class OpsPriceChangeOut(BaseModel):
    model: str
    price_in: float
    price_out: float
    currency: str
    changed_by: str
    reason: str
    changed_at: datetime


class OpsModelPriceOut(BaseModel):
    model: str
    kind: str
    aliases: list[str]                # aynı fiyatı taşıyan adlar (ör. hisar-judge)
    price_in: float                   # LİSTE fiyatı, 1M girdi tokeni (kurum fiyatı = liste × çarpan)
    price_out: float                  # LİSTE fiyatı, 1M çıktı tokeni
    initial_in: float                 # models.toml başlangıç değeri
    initial_out: float
    last_change: OpsPriceChangeOut | None    # None → models.toml fiyatı geçerli


class OpsPricesOut(BaseModel):
    currency: str
    models: list[OpsModelPriceOut]


class OpsPriceIn(BaseModel):
    price_in: float = Field(ge=0, le=1_000_000)
    price_out: float = Field(ge=0, le=1_000_000)
    reason: str = Field(min_length=3, max_length=300)


# --- asistan sağlığı (ADR-031) --------------------------------------------------------------------------

class AssistantHealthOut(BaseModel):
    slug: str
    name: str
    runs: int
    answered: int
    not_found: int                    # dayanak bulunamadı ("bulamadım" cevabı) — hata değil, doküman eksiği
    errors: int
    avg_ms: int
    p95_ms: int                       # en yavaş %5'in sınırı
    avg_context_tokens: int           # ortalama tahmini bağlam (token) — KV cache baskısı (ADR-032)
    windowed: int                     # geçmişi bütçeye sığmayıp kırpılan koşu sayısı
    errors_by_category: dict[str, int]   # limit | guard | context | timeout | model | search | internal
    liked: int = 0                    # 👍 / 👎 (ADR-036/038); içerik yok
    disliked: int = 0


class GuardBlocksOut(BaseModel):
    rule: str                         # TCKN, IBAN… ya da "word" (kelime listesi; kelime asla)
    count: int


class ConnectionHealthOut(BaseModel):
    connection: str
    calls: int
    failed: int
    failures_by_reason: dict[str, int]   # unreachable | tool_error | timeout


class RecentErrorOut(BaseModel):
    started_at: datetime
    assistant_slug: str
    assistant_name: str
    error_code: str
    error_category: str
    guard_rule: str | None
    request_id: str | None            # destek referansı (kullanıcının gördüğü istek kimliği)
    run_id: UUID | None = None        # koşu izi (ADR-050)


class RunToolOut(BaseModel):
    tool: str
    ok: bool
    error: str | None = None


class EndUserUsageOut(BaseModel):
    end_user: str
    runs: int
    prompt_tokens: int
    completion_tokens: int
    errors: int
    last_at: datetime | None = None


class RunSummaryOut(BaseModel):
    """Koşu izi (ADR-050): içeriksiz koşu satırı."""
    id: UUID
    assistant_slug: str
    assistant_name: str
    channel: str
    started_at: datetime
    duration_ms: int
    outcome: str
    finish: str | None
    error_code: str | None
    error_category: str | None
    guard_rule: str | None
    request_id: str | None
    prompt_tokens: int
    completion_tokens: int
    model_role: str | None
    turns: int
    retries: int
    fallback_used: bool
    tool_calls: list[RunToolOut]


class RunEventOut(BaseModel):
    """Zaman çizelgesi olayı: model turu, araç adımı, yeniden deneme ya da yedek model. Girdi / çıktı yok."""
    k: Literal["model", "tool", "retry", "fallback"]
    ms: int | None = None
    tokens: int | None = None
    tools: int | None = None          # model turunda istenen araç çağrısı sayısı
    fallback: bool | None = None
    problem: str | None = None        # empty | invalid_args | empty_final
    reason: str | None = None
    tool: str | None = None
    ok: bool | None = None
    error: str | None = None
    count: int | None = None
    pending: bool | None = None


class RunDetailOut(RunSummaryOut):
    timeline: list[RunEventOut]
    context_tokens: int
    history_dropped: int
    api_run_id: UUID | None


class HealthDayOut(BaseModel):
    slug: str
    day: date
    runs: int
    errors: int
    not_found: int
    p95_ms: int


class AssistantHealthReportOut(BaseModel):
    start: date
    end: date
    retention_days: int
    assistants: list[AssistantHealthOut]
    guard_blocks: list[GuardBlocksOut]
    connections: list[ConnectionHealthOut]
    recent_errors: list[RecentErrorOut]
    daily: list[HealthDayOut] = []    # asistan × gün (Analitik ısı haritası)
    pending_candidates: int = 0       # kurumda bekleyen değerlendirme adayı


class RatingDayOut(BaseModel):
    day: date
    up: int
    down: int


class AssistantInsightsOut(BaseModel):
    assistant_id: UUID | None                 # yerleşik asistanda yok
    slug: str
    name: str
    start: date
    end: date
    totals: MetricsOut
    daily: list[UsageDayOut]
    health: AssistantHealthOut | None
    guard_blocks: list[GuardBlocksOut]
    connections: list[ConnectionHealthOut]
    recent_errors: list[RecentErrorOut]
    evals: list[EvalScoreOut]                 # son değerlendirmeler, en yeni önce
    retention_days: int                       # koşu özeti saklama (sağlık bölümünün en çok geriye bakışı)
    topics_enabled: bool
    topics: list[QuestionTopicOut]
    topics_computed_at: datetime | None
    satisfaction: "SatisfactionOut"
    builtin: bool = False                     # genel / doküman asistanı: değerlendirme ve soru konuları yok
    satisfaction_daily: list[RatingDayOut] = []
    health_daily: list["HealthDayOut"] = []


# --- Kendini iyileştiren döngü (ADR-036) ----------------------------------------------------------------

FeedbackReason = Literal["wrong", "incomplete", "bad_source", "irrelevant", "other"]


class FeedbackIn(BaseModel):
    rating: Literal[1, -1]
    reason: FeedbackReason | None = None
    note: str | None = Field(default=None, max_length=500)
    share: bool = False               # soru + cevap maskeli olarak yöneticiyle paylaşılsın (değerlendirme adayı)


class FeedbackOut(BaseModel):
    rating: int
    reason: str | None
    note: str | None
    shared: bool


class SatisfactionOut(BaseModel):
    up: int
    down: int
    reasons: dict[str, int]           # yalnızca olumsuz geri bildirim nedenleri, sayı
    pending_candidates: int           # paylaşılmış, yöneticinin bakmadığı geri bildirim


class EvalCandidateOut(BaseModel):
    id: UUID
    rating: int
    reason: str | None
    note: str | None
    question: str                     # kişisel veri desenleriyle maskeli
    answer: str                       # asistanın verdiği cevap, maskeli
    sources: list[ChatSourceOut]
    created_at: datetime | None


# --- Kurum SSO'su (ADR-034) ------------------------------------------------------------------------------

class SsoConfigOut(BaseModel):
    protocol: Literal["oidc", "saml"]
    provider: Literal["entra", "adfs", "google", "okta", "other"]
    metadata_url: str
    client_id: str | None
    has_secret: bool                  # sır hiçbir zaman dönmez; onaylanınca veritabanından da silinir
    domain: str
    domain_verified: bool
    email_claim: str
    group_claim: str
    group_map: dict[str, str]
    submitted_by: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    review_note: str | None


class SsoServiceProviderOut(BaseModel):
    redirect_uri: str
    saml_entity_id: str
    saml_metadata_url: str


class SsoOut(BaseModel):
    # none | draft | submitted | rejected | live | live_pending | live_draft | disabled
    status: str
    config: SsoConfigOut | None
    service_provider: SsoServiceProviderOut
    dns_name: str | None
    dns_value: str | None
    claim_defaults: dict[str, dict[str, str]]     # "oidc/entra" → {email, group}: sihirbazın önerisi


class SsoIn(BaseModel):
    protocol: Literal["oidc", "saml"]
    provider: Literal["entra", "adfs", "google", "okta", "other"]
    metadata_url: str = Field(max_length=300)
    client_id: str | None = Field(default=None, max_length=200)
    client_secret: str | None = Field(default=None, max_length=500)    # boş = var olanı koru
    domain: str = Field(max_length=253)
    email_claim: str | None = Field(default=None, max_length=200)
    group_claim: str | None = Field(default=None, max_length=200)


class SsoGroupsIn(BaseModel):
    group_map: dict[str, str]


class SsoEnabledIn(BaseModel):
    enabled: bool


class OpsSsoRowOut(BaseModel):
    tenant_slug: str
    tenant_name: str
    protocol: str
    provider: str
    domain: str
    status: str
    live: bool
    enabled: bool
    submitted_by: str | None
    submitted_at: datetime | None
    updated_at: datetime | None


class OpsSsoDetailOut(BaseModel):
    status: str
    config: SsoConfigOut | None
    dns_name: str | None
    dns_value: str | None


class OpsSsoNoteIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)


AssistantInsightsOut.model_rebuild()
ConversationMessageOut.model_rebuild()


class SandboxDomainIn(BaseModel):
    """Sandbox ağ izin listesi (ADR-053): alan adı (`api.firma.com.tr`) ya da alt alan jokeri (`*.firma.com.tr`)."""
    domain: str = Field(min_length=3, max_length=260)
    note: str | None = Field(default=None, max_length=200)


class SandboxDomainOut(BaseModel):
    id: UUID
    domain: str
    note: str | None
    created_by: str | None
    created_at: datetime

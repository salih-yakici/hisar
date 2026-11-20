"""studio router'larının şemaları (M4 adım 4): asistan, şablon, yayın, sürüm, skill, bağımlılık uyarısı, kurum
ayarları, gömme ayarı. Portalın geri kalanı `schemas.py`'de (M6'da `apps/portal_api`'ye taşınırken bölünür)."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from apps.portal_api.api.conversations.schemas import (
    ChatIn,
    PortalChatIn,
)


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


class DefinitionIO(BaseModel):
    model: str = Field(min_length=1, max_length=40)        # rol; izinli olanlar GET /models (H18)
    system_prompt: str = Field(min_length=1)    # üst sınır kurumun kısıtı (assistant_prompt_max_chars), serviste
    tools: list[str] = Field(max_length=10)
    temperature: float = Field(default=0.2, ge=0, le=1)
    output_format: Literal["markdown", "text"] = "markdown"
    max_tool_calls: int = Field(default=8, ge=1, le=64)
    skills: list[str] = Field(default_factory=list, max_length=100)    # kurumun sınırı `skills_per_assistant`
    mcp: list[str] = Field(default_factory=list, max_length=100)   # bağlantı kısa adları; sınır mcp_per_assistant
    stream: bool = True                                           # cevap yazıldıkça aksın
    mcp_write: bool = False                                       # onaylı yazma (ADR-040)
    code_exec: bool = False                                       # kod çalıştırma, sandbox (ADR-042)
    api_write: Literal["off", "approve", "auto"] = "off"           # API'de yazma (ADR-046)
    api_auto_tools: list[str] = Field(default_factory=list)       # auto: onaysız çalışan yazma araçları
    delegates: list["DelegateIO"] = Field(default_factory=list, max_length=5)   # alt asistanlar (ADR-047)
    code_network: bool = False                                    # sandbox'tan izin listesine HTTPS (ADR-053)
    planning: bool = False                                        # otonom görevde uzun işte plan (OT O4)
    subtasks: bool = False
    plan_approval: bool = False
    user_memory: bool = False                                     # kullanıcı belleği (AM5)
    assistant_memory: bool = False                                # asistan belleği (AM5)
    task_memory: bool = False                                     # otonom görevde görev belleği (OT O4)
    browser: bool = False                                         # web tarayıcısı (TA, ADR-078)
    browser_read_only: bool = False                               # tarayıcıda yalnızca adres açma ve okuma
    voice: "VoiceChannelIO | None" = None                         # ses kanalı (SES S6); yoksa kapalı


class VoiceChannelIO(BaseModel):
    """Ses kanalı (SES S6, ADR-089): sesli görüşmede ses, karşılama, araya girme, sessizlik, süre, insana aktarma."""
    voice: str = Field(default="varsayilan", min_length=1, max_length=40)   # hazır ses ya da kurum sesinin UUID'si
    greeting: str = Field(default="", max_length=300)
    interruptions: bool = True
    silence_s: int = Field(default=20, ge=5, le=120)
    max_minutes: int = Field(default=10, ge=1, le=30)
    handoff: str = Field(default="", max_length=300)
    checklist: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=10)  # S6b
    filler: bool = True             # araç başlarken / cevap gecikince ara cümle (bekleme ifadeleri)
    silence_check: bool = True      # sessizlikte önce sor, sürerse vedalaşıp kapat
    filler_after_s: float = Field(default=2.0, ge=0, le=10, multiple_of=0.5)   # ara cümle bu süre cevap yoksa


class DelegateIO(BaseModel):
    """Alt asistan: kurumun yayınlanmış başka bir asistanı; `when` modele ne zaman soracağını söyler."""
    assistant: str = Field(min_length=3, max_length=50)
    when: str = Field(min_length=1, max_length=300)


ToolScope = Literal["documents", "code", "browser", "browser_write", "connections", "connections_write"]


class SkillOut(BaseModel):
    """Asistan formunun skill listesi: platform + kurumun yayınlanmış skill'leri (ADR-045)."""
    slug: str
    name: str
    category: str
    description: str
    kind: Literal["format", "task"] = "format"
    source: Literal["platform", "org"] = "platform"
    version: int = 1
    allowed_tools: list[str] = []
    tool_scope: list[str] = []                 # alt görevin araç grupları (AM3)
    files: list[str] = []                      # ek dosyaların yolları (içerik ayrı)
    suggested_for: list[str] = []              # önerildiği MCP katalog kartları


class PlatformSkillOut(SkillOut):
    body: str
    scripts: list[str] = []                    # H5'e (sandbox) kadar çalıştırılmayan betikler


class SkillIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=1024)
    kind: Literal["format", "task"]
    category: str = Field(default="", max_length=40)
    body: str = Field(min_length=1, max_length=200_000)
    files: dict[str, str] = {}
    tool_scope: list[ToolScope] = []


class SkillCreateIn(SkillIn):
    slug: str = Field(min_length=1, max_length=64)


class TenantSkillOut(BaseModel):
    slug: str
    title: str
    description: str
    kind: Literal["format", "task"]
    category: str
    body: str
    files: dict[str, str]
    tool_scope: list[str] = []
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
    kind: Literal["format", "task"]
    category: str
    body: str
    files: dict[str, str]
    tool_scope: list[str] = []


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
    task_prompt: str = ""           # görev oluşturulurken önerilen istek (GK)
    published_at: datetime | None = None    # operatörün yayımladığı şablon (SK): "yeni" rozeti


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
    allowed_groups: list[str] = []           # AY: boş = kurumdaki herkes; dolu = yalnızca bu gruplar (+ yöneticiler)
    archived_at: datetime | None = None      # AR: arşivde (hiçbir kanalda çalışmaz, konuşmaları okunur)
    template_update: int | None = None      # şablonun kurumun görmesi gereken yeni sürümü (SK)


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
    source: Literal["platform", "org"]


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


class AssistantAccessIn(BaseModel):
    """Kimler kullanabilir (AY): boş liste = kurumdaki herkes. Koleksiyon grup kuralıyla aynı biçim."""
    allowed_groups: list[str] = Field(default_factory=list, max_length=200)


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


class AssistantChatIn(PortalChatIn):
    draft: AssistantDraftIn | None = None

    @model_validator(mode="after")
    def _draft_is_stateless(self):
        if self.draft is not None and self.messages is None:
            raise ValueError("taslak denemesi messages ile (saklanmaz)")
        return self


class AssistantPreviewChatIn(ChatIn):
    draft: AssistantDraftIn


class ArchiveIn(BaseModel):
    cancel_runs: bool = False                # süren koşuları iptal edip arşivle


class ArchiveImpactOut(BaseModel):
    """Arşivlemeden / silmeden önce (AR): yalnızca `busy_runs` arşivi engeller; diğerleri uyarı."""
    busy_runs: int
    tasks: int
    delegated_by: list[str]
    embed_enabled: bool
    api_calls_30d: int


class TemplateUpdateOut(BaseModel):
    """Şablonun yeni sürümü (SK): bugünkü taslak ↔ uygulanınca olacak tanım; fark ön yüzde hesaplanır."""
    template_slug: str
    template_name: str
    from_version: int | None
    to_version: int
    current: DefinitionIO
    proposed: DefinitionIO


class TemplateVersionIn(BaseModel):
    version: int = Field(ge=1)

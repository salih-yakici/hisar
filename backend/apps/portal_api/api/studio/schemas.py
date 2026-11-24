"""studio router'larının şemaları (M4 adım 4): asistan, şablon, yayın, sürüm, bağımlılık uyarısı, kurum ayarları,
gömme ayarı; skill şemaları `skill_schemas.py`. Portalın geri kalanı `schemas.py`'de (M6'da `apps/portal_api`'ye
taşınırken bölünür)."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from apps.portal_api.api.conversations.schemas import (
    ChatIn,
    PortalChatIn,
)
from apps.portal_api.api.schemas import OutModel
from modules.studio.contract import DEFAULT_RETRIEVAL_MODE, Environment, IssueKind, IssueTarget, RetrievalMode


class GeneralAssistantIn(BaseModel):
    enabled: bool
    instructions: str = Field(default="", max_length=4000)


class AgentSettingsIn(BaseModel):
    instructions: str = Field(default="", max_length=4000)


class AgentSettingsOut(OutModel):
    instructions: str                 # kurumun bütün asistanlarına (katmanlı talimat, docs/19 §3.1)
    changed_by: str | None
    changed_at: datetime | None


class GeneralAssistantOut(OutModel):
    enabled: bool
    instructions: str                 # kurumun talimatı (temel talimatın ardına eklenir)
    changed_by: str | None
    changed_at: datetime | None


class DefinitionIO(OutModel):
    model: str = Field(min_length=1, max_length=40)        # rol; izinli olanlar GET /models (H18)
    system_prompt: str = Field(min_length=1)    # üst sınır kurumun kısıtı (assistant_prompt_max_chars), serviste
    tools: list[str] = Field(max_length=10)
    temperature: float = Field(default=0.2, ge=0, le=1)
    output_format: Literal["markdown", "text"] = "markdown"
    max_tool_calls: int = Field(default=8, ge=1, le=64)
    skills: list[str] = Field(default_factory=list[str], max_length=100)    # kurumun sınırı `skills_per_assistant`
    mcp: list[str] = Field(default_factory=list[str], max_length=100)   # bağlantı kısa adları; sınır mcp_per_assistant
    stream: bool = True                                           # cevap yazıldıkça aksın
    mcp_write: bool = False                                       # onaylı yazma (ADR-040)
    code_exec: bool = False                                       # kod çalıştırma, sandbox (ADR-042)
    api_write: Literal["off", "approve", "auto"] = "off"           # API'de yazma (ADR-046)
    api_auto_tools: list[str] = Field(default_factory=list[str])       # auto: onaysız çalışan yazma araçları
    delegates: list["DelegateIO"] = Field(default_factory=list["DelegateIO"], max_length=5)   # alt asistanlar (ADR-047)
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
    retrieval_mode: RetrievalMode = DEFAULT_RETRIEVAL_MODE        # doküman araması kipi (RM)


class VoiceChannelIO(OutModel):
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


class DelegateIO(OutModel):
    """Alt asistan: kurumun yayınlanmış başka bir asistanı; `when` modele ne zaman soracağını söyler."""
    assistant: str = Field(min_length=3, max_length=50)
    when: str = Field(min_length=1, max_length=300)


class EvaluationOut(OutModel):
    passed: int
    total: int
    date: str


class TemplateOut(OutModel):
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


class _AssistantCard(OutModel):
    """Asistanın vitrini (YT3 K7): kullanan da görür — ad, açıklama, görünüm, sohbet ekranının ihtiyacı."""
    id: UUID
    slug: str
    model_name: str                 # API'de kullanılacak ad: assistant:<slug>
    name: str
    description: str | None
    template_slug: str | None
    template_name: str | None
    verified: bool
    avatar: str | None = None       # preset:<ikon>-<ton> | upload:<kısa sha> (görsel: …/avatar.webp) | None
    published_version: int | None = None     # None: hiç yayınlanmadı (kanallarda görünmez)
    published_at: datetime | None = None
    archived_at: datetime | None = None      # AR: arşivde (hiçbir kanalda çalışmaz, konuşmaları okunur)
    # Sohbet ekranının düğmeleri, yayın sürümünden (sohbetin çalıştırdığı; taslak değil): sesli görüşme, kod çalıştırma
    voice: bool = False
    code_exec: bool = False
    example_questions: list[str] = []        # açılış soruları (K7): şablonun örnek soruları; sohbet ekranında öneri


class AssistantShowcaseOut(_AssistantCard):
    """Yalnızca kullanana (YT3 K7): talimat, araçlar, koleksiyonlar, sürümler ve erişim grupları yok."""
    access: Literal["use"]


class AssistantOut(_AssistantCard):
    """Tanımın tamamı: `görür` ve üstüne (ya da asistan modül iznine, K7)."""
    access: Literal["view", "edit", "delete"]     # YT3: kişinin kademesi (düğmeler buna göre; rol adına bakılmaz)
    definition: DefinitionIO
    collection_ids: list[UUID]
    created_at: datetime
    updated_at: datetime
    # Yaşam döngüsü (ADR-043): `definition` / `collection_ids` TASLAKTIR; kanallar `published_version`'ı çalıştırır
    has_unpublished_changes: bool = False
    draft_changed_at: datetime | None = None
    test_version: int | None = None          # test ortamının sürümü (ADR-047); `assistant:<ad>@test`
    allowed_groups: list[str] = []           # AY: boş = kurumdaki herkes; dolu = yalnızca bu gruplar (+ yöneticiler)
    # YT3 kademeleri: yalnızca erişimi değiştirebilene (studio.assistants.manage); diğerlerine null
    view_groups: list[str] | None = None
    edit_groups: list[str] | None = None
    delete_groups: list[str] | None = None
    template_update: int | None = None      # şablonun kurumun görmesi gereken yeni sürümü (SK)


# GET /assistants ve /assistants/{id}: kademeye göre vitrin ya da tanım (K7); `access` ayırır
AssistantView = Annotated[AssistantOut | AssistantShowcaseOut, Field(discriminator="access")]


class PublishIn(BaseModel):
    note: str = Field(min_length=1, max_length=500)
    target: Literal["all", "test"] = "all"    # all: üretim + test; test: yalnızca test ortamı (ADR-047)


class RestoreIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class AssistantVersionOut(OutModel):
    version: int
    note: str
    published_by: str | None
    published_at: datetime
    fingerprint: str
    active: bool
    test: bool = False                       # test ortamının sürümü (ADR-047)


class VersionSkillOut(OutModel):
    slug: str
    name: str
    version: int
    source: Literal["platform", "org"]


class AssistantVersionDetailOut(AssistantVersionOut):
    skills: list[VersionSkillOut] = []          # sürüme kopyalanmış skill'ler (ADR-045)
    definition: "DefinitionIO"
    collection_ids: list[UUID]


class LastEvalOut(OutModel):
    score: int                      # 0–100
    finished_at: datetime | None
    matches_draft: bool             # bu taslakla mı koştu


class RuleResultOut(OutModel):
    rule: Literal["min_eval_score", "require_eval"]
    ok: bool
    detail: str


class SkillUpdateOut(OutModel):
    slug: str
    name: str
    published_version: int | None
    current_version: int


class PublishCheckOut(OutModel):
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
    """Kademe grupları (AY; YT3 K1): kullanır boş liste = kurumdaki herkes; görür / düzenler / siler verilmezse
    değişmez. Kademe başına sınır `resource_groups_max` (serviste). Koleksiyon grup kuralıyla aynı biçim."""
    allowed_groups: list[str] = Field(default_factory=list[str], max_length=200)
    view_groups: list[str] | None = Field(default=None, max_length=200)
    edit_groups: list[str] | None = Field(default=None, max_length=200)
    delete_groups: list[str] | None = Field(default=None, max_length=200)


class AvatarPresetIn(BaseModel):
    preset: str = Field(min_length=1, max_length=48)   # <ikon>-<ton> (40 hazır YZ avatarı, ADR-039)


class AssistantCreateIn(BaseModel):
    template_slug: str | None = Field(default=None, min_length=1, max_length=60)   # yoksa şablonsuz (definition şart)
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    collection_ids: list[UUID] = Field(default_factory=list[UUID], max_length=20)
    definition: DefinitionIO | None = None            # adım adım form: özelleştirilmiş tanım


class AssistantUpdateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    definition: DefinitionIO
    collection_ids: list[UUID] = Field(default_factory=list[UUID], max_length=20)


class AssistantDraftIn(BaseModel):
    definition: DefinitionIO
    collection_ids: list[UUID] = Field(default_factory=list[UUID], max_length=20)


class DependencyIssueOut(OutModel):
    """Bağımlılık sorunu (ADR-049): çalışan asistanı durdurmaz, görünür kılar."""
    kind: IssueKind
    severity: Literal["warning", "info"]
    target: IssueTarget
    subject: str
    message: str
    version: int | None = None
    case: int | None = None


class AssistantIssuesOut(OutModel):
    assistant_id: UUID
    slug: str
    name: str
    warnings: int
    infos: int


class AffectedAssistantOut(OutModel):
    id: UUID
    slug: str
    name: str


class EmbedSettingsIn(BaseModel):
    enabled: bool
    allowed_origins: list[str] = Field(default_factory=list[str], max_length=20)
    write_enabled: bool = False                # ADR-046: pencerede onaylı yazma (ziyaretçi kimliğiyle)
    environment: Environment = Environment.PRODUCTION   # ADR-047: pencerenin varsayılan ortamı


class EmbedSettingsOut(OutModel):
    enabled: bool
    allowed_origins: list[str]
    write_enabled: bool = False
    environment: Environment = Environment.PRODUCTION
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


class ArchiveImpactOut(OutModel):
    """Arşivlemeden / silmeden önce (AR): yalnızca `busy_runs` arşivi engeller; diğerleri uyarı."""
    busy_runs: int
    tasks: int
    delegated_by: list[str]
    embed_enabled: bool
    api_calls_30d: int


class TemplateUpdateOut(OutModel):
    """Şablonun yeni sürümü (SK): bugünkü taslak ↔ uygulanınca olacak tanım; fark ön yüzde hesaplanır."""
    template_slug: str
    template_name: str
    from_version: int | None
    to_version: int
    current: DefinitionIO
    proposed: DefinitionIO


class TemplateVersionIn(BaseModel):
    version: int = Field(ge=1)

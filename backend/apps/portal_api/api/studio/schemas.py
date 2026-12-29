"""studio router'larının şemaları (M4 adım 4): asistan, şablon, yayın, sürüm, bağımlılık uyarısı, kurum ayarları,
gömme ayarı; skill şemaları `skill_schemas.py`. Portalın geri kalanı `schemas.py`'de (M6'da `apps/portal_api`'ye
taşınırken bölünür)."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from apps.portal_api.api.conversations.schemas import (
    ChatActionIn,
    PortalChatIn,
    PortalChatMessageIn,
)
from apps.portal_api.api.schemas import OutModel
from apps.shared.api.templates import DefinitionIO
from modules.inference.contract import ReasoningEffort
from modules.knowledge.contract import MAX_COLLECTIONS
from modules.studio.contract import Environment, IssueKind, IssueTarget


class GeneralAssistantIn(BaseModel):
    enabled: bool
    instructions: str | None = Field(default=None, max_length=4000)   # gönderilmezse değişmez, "" boşaltır
    # Kurumun verdiği ad ve hazır simge (IKK): anahtar yok → değişmez; null → boş (varsayılan ad / simge)
    name: str | None = Field(default=None, min_length=1, max_length=40)
    avatar: str | None = Field(default=None, min_length=1, max_length=48)   # preset:<ikon>-<ton>
    # GY yetenek anahtarları (adlar `GeneralSwitch`): None = değişmez
    code_exec: bool | None = None
    file_upload: bool | None = None
    documents: bool | None = None
    user_memory: bool | None = None
    web_search: bool | None = None
    plan_mode_allowed: bool | None = None
    charts: bool | None = None
    presentations: bool | None = None
    voice_call: bool | None = None    # genel sohbette sesli görüşme (GSA; varsayılan kapalı)
    # Genel sohbetin düşünme seviyesi (RE): anahtar yok → değişmez; null → boş (gönderilmez, sunucu varsayılanı);
    # genel sohbetin rolünün modelinin listesinde olmayan 422 (`field: reasoning_effort`)
    reasoning_effort: ReasoningEffort | None = None
    # Genel sohbet görüşmesinin sesi (GSS): hazır ses adı ya da kurum sesinin UUID'si; anahtar yok → değişmez; null →
    # boş (görüşme sesi, Duru); genel sohbete uygun olmayan ses tek 422 (`field: voice`, neden ayırt edilmez)
    voice: str | None = Field(default=None, min_length=1, max_length=40)


class GeneralAssistantSetupIn(BaseModel):
    """Kurumun ilk kurulumu (IKK): ekranda görünen son metin talimata aynen yazılır."""
    name: str = Field(min_length=1, max_length=40)
    instructions: str = Field(min_length=1, max_length=4000)
    avatar: str | None = Field(default=None, min_length=1, max_length=48)   # preset:<ikon>-<ton>; yok → değişmez


class AgentSettingsIn(BaseModel):
    instructions: str = Field(default="", max_length=4000)


class AgentSettingsOut(OutModel):
    instructions: str                 # kurumun bütün asistanlarına (katmanlı talimat, docs/19 §3.1)
    changed_by: str | None
    changed_at: datetime | None


class GeneralAssistantOut(OutModel):
    """Herkese açık (Sohbet ekranı): bağlı koleksiyonlar burada yok, ayrı uçta ve izinle (GY TN1)."""
    enabled: bool
    instructions: str                 # kurumun talimatı (temel talimatın ardına eklenir)
    changed_by: str | None
    changed_at: datetime | None
    # GY yetenek anahtarları (adlar `GeneralSwitch`); sunucu hep doldurur
    code_exec: bool | None = None
    file_upload: bool | None = None
    documents: bool | None = None
    user_memory: bool | None = None
    web_search: bool | None = None
    plan_mode_allowed: bool | None = None
    charts: bool | None = None
    presentations: bool | None = None
    voice_call: bool | None = None
    reasoning_effort: ReasoningEffort | None = None   # genel sohbetin düşünme seviyesi (RE); boş → gönderilmez
    # Genel sohbetin rolünün (`strong`) modeli resim görüyor mu (GR); kurum anahtarı ayrı (`GET /tenants/me` kısıtları)
    image_input: bool | None = None
    # Genel sohbet görüşmesinin sesi (GSS): null → seçilmedi, görüşme sesi (Duru)
    voice: str | None = None
    # Sesin (seçilmediyse görüşme sesinin) kurumda kullanılabilirliği, kurum düzeyinde (çağırandan bağımsız): false →
    # görüşme Duru'ya düşer (ekranda uyarı); null → değerlendirilmedi (kurulum seslendiremiyor)
    voice_available: bool | None = None
    name: str | None = None           # kurumun verdiği ad (IKK); boş → "Genel asistan"
    avatar: str | None = None         # preset:<ikon>-<ton>; boş → varsayılan simge


class GeneralAssistantCollectionsIn(BaseModel):
    collection_ids: list[UUID] = Field(default_factory=list[UUID], max_length=MAX_COLLECTIONS)


class GeneralAssistantCollectionsOut(OutModel):
    collection_ids: list[UUID]        # genel sohbete bağlı (kullanıcı çalışmada yalnızca erişebildiğinde arar)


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
    # Yayın sürümünün modeli resim görüyor mu (GR); yayınsızda null. Kurum anahtarı ayrı (`GET /tenants/me` kısıtları)
    image_input: bool | None = None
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
    definition: DefinitionIO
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


# Taslak denemesi (Dene, durumsuz): alan kümesi bugünkü gibi; ileti portal şemasıyla (GSA, asıl sınır kurumdan),
# gömmenin `ChatIn`'i 4.000'de ayrı kalır
class AssistantPreviewChatIn(BaseModel):
    messages: list[PortalChatMessageIn] = Field(min_length=1, max_length=20)
    action: ChatActionIn | None = None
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

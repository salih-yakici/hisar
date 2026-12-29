"""studio kayıtları (M4 adım 2): asistan taslağı, yayın sürümü, yayın kuralları ve denetimi, bağımlılık uyarısı, genel
asistan ve kurum talimatı. Portal router'ları ve kiracı işlemi bunları sözleşmeden kullanır (docs/03 › Asistanlar)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal, Protocol
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level
from modules.inference.contract import ReasoningEffort
from modules.knowledge.contract import MAX_COLLECTIONS
from modules.studio.contract.definition import Definition, fingerprint
from modules.studio.contract.templates import Template

if TYPE_CHECKING:                       # evaluation sözleşmesi studio'yu import eder (döngü olmasın)
    from modules.evaluation.contract import LastEval


@dataclass(frozen=True)
class Assistant:
    id: UUID
    slug: str
    name: str
    description: str | None
    template_slug: str | None
    template_version: int | None
    definition: Definition
    collection_ids: tuple[UUID, ...]
    created_at: datetime
    updated_at: datetime
    avatar: str | None = None       # preset:<ikon>-<ton> | upload:<sha kısaltması> | None (ADR-039)
    # Yaşam döngüsü (ADR-043): bu kayıt TASLAK; kanallar etkin yayın sürümünü çalıştırır
    published_version: int | None = None
    published_fingerprint: str | None = None
    published_at: datetime | None = None
    draft_changed_at: datetime | None = None
    test_version: int | None = None     # test ortamının sürümü (ADR-047); published_version = üretim
    # Erişim (AY, göç 0060): boş = kurumdaki herkes; dolu = yalnızca grubu kesişen üye. Tanımın parçası DEĞİL:
    # yayın gerektirmez, taslağa ve yayına birlikte uygulanır
    allowed_groups: tuple[str, ...] = ()
    # Arşiv (AR, göç 0065): hiçbir kanalda çalışmaz, konuşmaları okunur; kalıcı silme yalnızca arşivden
    archived_at: datetime | None = None
    # Şablon güncellemesi (SK, göç 0073): kurumun "şimdilik değil" dediği şablon sürümü
    template_dismissed_version: int | None = None
    # YT3 kademeleri (göç 0104): görür / düzenler / siler grupları (allowed_groups kullanır)
    view_groups: tuple[str, ...] = ()
    edit_groups: tuple[str, ...] = ()
    delete_groups: tuple[str, ...] = ()
    # Vitrin (YT3 adım 8a): kanalların çalıştırdığı yayın sürümünde sesli kanal / kod çalıştırma var mı (taslak değil)
    published_voice: bool = False
    published_code_exec: bool = False
    published_model: str | None = None     # yayın sürümünün model rolü (GR vitrin `image_input`); yayınsızda None

    @property
    def grants(self) -> Grants:
        return Grants(self.allowed_groups, self.view_groups, self.edit_groups, self.delete_groups)

    @property
    def draft_fingerprint(self) -> str:
        return fingerprint(self.definition, self.collection_ids)

    @property
    def has_unpublished_changes(self) -> bool:
        return self.published_fingerprint != self.draft_fingerprint


class Granted(Protocol):
    """Kademe grupları taşıyan asistan kaydı (studio `Assistant`, evaluation `EvalAssistant`)."""

    @property
    def grants(self) -> Grants: ...


@dataclass(frozen=True)
class AssistantLevels:
    """Erişim değişikliği (YT3): dört kademenin grupları; yalnızca `studio.assistants.manage` değiştirir."""
    allowed: list[str]
    view: list[str] | None = None       # None: değişmez
    edit: list[str] | None = None
    delete: list[str] | None = None


def can_use(*, manager: bool, groups: tuple[str, ...] | list[str], grants: Grants) -> bool:
    """Asistanı kim kullanabilir (AY; YT3 kademe kuralı `hisar_core.resource_access`): yönetici (`content.view_all`)
    hepsini; üye kullanır listesi boşsa ya da (etkin) grubu herhangi bir kademeyle kesişirse (görür / düzenler /
    siler kullanmayı kapsar). Bütün kanallar bu kuralı kullanır (portal, görev, gömme, alt asistan, sesli görüşme;
    API anahtarında kısıtlı asistan kapalı)."""
    return level(groups, grants, Level.USE if manager else None) is not None


def module_level(principal: Principal) -> Level | None:
    """Modül izninin kademe karşılığı (YT3): bütün asistanları kapsar, kaynak bağı eksiltmez.
    `.manage` → düzenler; `.publish` → görür (yayınladığını görür, yayın kademe kuralında ayrıca açık, K8);
    `studio.assistants.delete` → görür (arşivdekini kalıcı silmeyi ayrıca açar, düzenleme vermez — karar 10);
    `content.view_all` → kullanır."""
    if principal.can(Perm.ASSISTANTS_MANAGE):
        return Level.EDIT
    if principal.can(Perm.ASSISTANTS_PUBLISH) or principal.can(Perm.ASSISTANTS_DELETE):
        return Level.VIEW
    return Level.USE if principal.can(Perm.CONTENT_VIEW_ALL) else None


def access_level(principal: Principal, assistant: Granted) -> Level | None:
    """Kişinin asistandaki kademesi (`hisar_core.resource_access.level`); hiçbiri değilse None."""
    return level(principal.groups, assistant.grants, module_level(principal))


def can_change_access(principal: Principal) -> bool:
    """Kademe gruplarını yalnızca modül izni değiştirir (YT3: kaynak üzerinden genişleme yok)."""
    return principal.can(Perm.ASSISTANTS_MANAGE)


def require_guard_off_allowed(principal: Principal, definition: Definition) -> None:
    """Gövdeden gelen taslakta (deneme, taslakla sohbet, formdaki taslakla değerlendirme) "Koruma kapalı" yalnızca
    asistan izniyle (KYR sürüm 5; Ek 6 madde 5 a): yoksa 403 `forbidden`. Açık tanımda bir şey aranmaz."""
    if not definition.guard_enabled:
        principal.require(Perm.ASSISTANTS_MANAGE)


def require_level[A: Granted](principal: Principal, assistant: A | None, needed: Level, *,
                              publish: bool = False) -> A:
    """Kaynak kapısı (YT3 §4): kullanamıyorsa 404 (varlık sızmaz), kullanıp kademesi yetmiyorsa 403.
    `publish`: yayın işlemi — `düzenler` ya da `studio.assistants.publish` (K8)."""
    found = access_level(principal, assistant) if assistant is not None else None
    if assistant is None or found is None:
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    if found < needed and not (publish and principal.can(Perm.ASSISTANTS_PUBLISH)):
        raise AppError("forbidden", 403, "Bu asistanda yetkin yetmiyor",
                       [{"field": "access", "issue": needed.name.lower()}])
    return assistant


def available_update(assistant: Assistant, template: Template | None) -> int | None:
    """Şablonun yeni sürümü (SK): kurumun görmesi gereken sürüm; yoksa, arşivdeyse, şablon vitrinde
    değilse (`listed`, SOS) ya da o sürüme "şimdilik değil" denmişse None. Liste rozeti, asistan sayfasındaki şerit ve
    güncelleme uçları bunu kullanır."""
    if template is None or not template.listed:
        return None
    if assistant.template_slug != template.slug or assistant.archived_at is not None:
        return None
    if template.version <= (assistant.template_version or 0):
        return None
    return None if assistant.template_dismissed_version == template.version else template.version


def is_verified(assistant: Assistant, catalog: dict[str, Template]) -> bool:
    """"Doğrulanmış şablon" rozeti: şablon doğrulanmış VE tanım şablondakiyle aynı. Talimat ya da araç
    değiştiyse garanti şablona aittir, asistana değil → "özel asistan" (docs/07)."""
    template = catalog.get(assistant.template_slug or "")
    return bool(template and template.verified and template.definition == assistant.definition)


def clean_collection_ids(ids: list[UUID]) -> tuple[UUID, ...]:
    unique = tuple(dict.fromkeys(ids))
    if len(unique) > MAX_COLLECTIONS:
        raise AppError("validation_error", 422, f"En fazla {MAX_COLLECTIONS} koleksiyon bağlanabilir")
    return unique


# --- yayın (ADR-043) ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class AssistantVersion:
    version: int
    definition: Definition
    collection_ids: tuple[UUID, ...]
    fingerprint: str
    note: str
    published_by: str | None
    published_at: datetime
    skills_snapshot: dict[str, Any] | None = None  # yayındaki skill içerikleri (ADR-043/045); None = göçle gelen v1


@dataclass(frozen=True)
class SkillUpdate:
    """Taslakta seçili skill'in yayındaki asistan sürümüne göre değişmesi (ör. kurum skill'i v2 → v3)."""

    slug: str
    name: str
    published_version: int | None       # yayındaki asistan sürümündeki skill sürümü; None = yeni eklendi
    current_version: int


@dataclass(frozen=True)
class PublishRules:
    min_eval_score: int | None = None     # 0–100: son değerlendirme (bu taslakla) en az bu skor
    require_eval: bool = False            # son değişiklikten sonra en az bir değerlendirme
    changed_by: str | None = None
    changed_at: datetime | None = None
    # Dört göz bayrakları platformun onay sözleşmesinde (`ApprovalRules`, HS)


@dataclass(frozen=True)
class RuleResult:
    rule: str                             # min_eval_score | require_eval
    ok: bool
    detail: str


@dataclass(frozen=True)
class PublishCheck:
    has_changes: bool
    last_eval: LastEval | None
    eval_matches_draft: bool
    rules: list[RuleResult]
    skill_updates: list[SkillUpdate] = field(default_factory=list[SkillUpdate])  # tanım aynı, seçili skill içeriği yeni
    needs_approval: bool = False          # dört göz (ADR-052): yayın başka bir yöneticinin onayına gider

    @property
    def can_publish(self) -> bool:
        return self.has_changes and all(r.ok for r in self.rules)


# --- bağımlılık uyarıları (ADR-049) ------------------------------------------------------------------------
WARNING, INFO = "warning", "info"


class IssueKind(StrEnum):
    CONNECTION_MISSING = "connection_missing"
    CONNECTION_UNAPPROVED = "connection_unapproved"
    CONNECTION_NARROWER_ACCESS = "connection_narrower_access"
    VOICE_NARROWER_ACCESS = "voice_narrower_access"
    WRITE_TOOLS_GONE = "write_tools_gone"
    AUTO_TOOL_STALE = "auto_tool_stale"
    SKILL_MISSING = "skill_missing"
    DELEGATE_MISSING = "delegate_missing"
    DELEGATE_UNPUBLISHED = "delegate_unpublished"
    DELEGATE_CYCLE = "delegate_cycle"
    DELEGATE_NARROWER_ACCESS = "delegate_narrower_access"
    EVAL_TOOL_MISSING = "eval_tool_missing"
    EVAL_SCHEMA_CHANGED = "eval_schema_changed"


class IssueTarget(StrEnum):
    """Sorunun görüldüğü yer: taslak, yayındaki ya da test sürümü, değerlendirme soruları."""
    DRAFT = "draft"
    PRODUCTION = "production"
    TEST = "test"
    EVAL = "eval"


@dataclass(frozen=True)
class Issue:
    kind: IssueKind
    severity: str      # warning | info
    target: IssueTarget
    subject: str       # bağlantı / skill / asistan kısa adı, araç adı
    message: str
    version: int | None = None
    case: int | None = None     # değerlendirme sorusunun sırası (1'den)


@dataclass(frozen=True)
class AssistantIssues:
    assistant: Assistant
    issues: list[Issue]

    @property
    def warnings(self) -> int:
        return sum(1 for i in self.issues if i.severity == WARNING)


# --- genel asistan (ADR-037) ve kurum talimatı (docs/19 §3.1) ---------------------------------------------
GENERAL_SLUG = "general-assistant"
GENERAL_NAME = "Genel asistan"
GENERAL_MODEL = f"assistant:{GENERAL_SLUG}"
GENERAL_ROLE = "strong"     # genel sohbetin model rolü (ANAYASA §7.5); düşünme seviyesi bu rolün listesinden (RE)

# Genel asistanın talimat alanının varsayılan metni (AHD2 Ek C 1, harfiyen onaylı): kurum değiştirir ya da siler
GENERAL_DEFAULT_INSTRUCTIONS = ("Kullanıcının dilinde, kısa ve net cevap ver. Bilmediğin bilgiyi uydurma; emin "
                                "olmadığın yerde bunu söyle.")


class GeneralSetupState(StrEnum):
    """Kurumun ilk kurulumu (IKK, göç 0138). Yalnızca portal ekranının akışıdır, yetki sınırı değildir."""
    PENDING = "pending"               # bitirilmedi (satırı olmayan yeni kurum da)
    REMINDER = "reminder"             # göçten önceki kurum: kilitlenmez, yöneticiye hatırlatılır
    DONE = "done"


GeneralIdentityField = Literal["name", "avatar"]      # sütun ve ayar alanı adları


class GeneralSwitch(StrEnum):
    """Genel sohbet yeteneklerinin kurum anahtarları (GY, ADR-037 eki). Ad tek yerde: tablo sütunu
    (`tenant_general_assistant`), `GeneralAssistantSettings` alanı, portal alanı ve denetim ayrıntısı bu adı taşır."""
    CODE_EXEC = "code_exec"           # kod çalıştırma (kalıcı çalışma alanı, ağsız)
    FILE_UPLOAD = "file_upload"       # dosya ekleme (metin ve ham ek)
    DOCUMENTS = "documents"           # genel sohbete bağlı koleksiyonlarda belge araması
    USER_MEMORY = "user_memory"       # kişisel bellek (kullanıcı ayrıca açar)
    WEB_SEARCH = "web_search"         # web araması (kurumun web araması izniyle birlikte)
    PLAN_MODE_ALLOWED = "plan_mode_allowed"   # plan modu (açık: "Gerektiğinde" kipi; göç 0123)
    CHARTS = "charts"                 # grafik (`chart` görev skill'i; göç 0124)
    PRESENTATIONS = "presentations"   # sunum (araç ve `presentation` skill'i, kurum sunum kısıtıyla birlikte; göç 0124)
    VOICE_CALL = "voice_call"         # sesli görüşme (ses bileti genel hedefle; göç 0127, varsayılan kapalı)


@dataclass(frozen=True)
class GeneralAssistantSettings:
    """Sohbet ekranının yerleşik asistanı; talimat agent-service'te temel talimatın ardına eklenir. Satır yoksa
    varsayılan: açık, varsayılan talimatla; boş kaydedilen talimat boş kalır. Anahtarlar sütun varsayılanıyla aynı (göç
    0122–0124, 0127; eşitliği test denetler). Genel sohbete bağlı koleksiyonlar bu kayıtta değil
    (`GeneralAssistantSetup`): ayar üyeye de okunur.
    `reasoning_effort`: genel sohbetin düşünme seviyesi (RE, göç 0125); boş → gönderilmez, sunucu varsayılanı (Qwen4:
    kapalı). `voice_call` (GSA, göç 0127): genel sohbette sesli görüşme, varsayılan kapalı. `voice` (GSS, göç 0129):
    görüşmenin sesi (hazır ses adı ya da kurum sesi UUID'si); boş → görüşme sesi (voice `CALL_VOICE`).
    `name`, `avatar` (IKK, göç 0138): kurumun verdiği ad ve hazır simge; boş → `GENERAL_NAME` ve varsayılan simge.
    Yalnızca ekranda görünür, modele gitmez (ADR-111)."""
    enabled: bool = True
    instructions: str = GENERAL_DEFAULT_INSTRUCTIONS
    changed_by: str | None = None
    changed_at: datetime | None = None
    code_exec: bool = True
    file_upload: bool = True
    documents: bool = True
    user_memory: bool = True
    web_search: bool = False
    plan_mode_allowed: bool = True
    charts: bool = True
    presentations: bool = True
    voice_call: bool = False
    reasoning_effort: ReasoningEffort | None = None
    voice: str | None = None
    name: str | None = None
    avatar: str | None = None
    setup_state: GeneralSetupState = GeneralSetupState.PENDING

    def switches(self) -> dict[GeneralSwitch, bool]:
        """Anahtar → durum (`GeneralSwitch` sırasıyla)."""
        return {s: bool(getattr(self, s.value)) for s in GeneralSwitch}


@dataclass(frozen=True)
class GeneralAssistantSetup:
    """Genel sohbetin çalışmada okunan hâli (`AssistantCatalog.general_settings`): kurum ayarı ve genel sohbete
    bağlı koleksiyon kimlikleri (görünürlük çalışmada kullanıcının erişimiyle süzülür)."""
    settings: GeneralAssistantSettings
    collection_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True)
class AgentSettings:
    """Kurum talimatı: kurumun bütün asistanlarına; platform kurallarından sonra, asistanın görevinden önce."""
    instructions: str = ""
    changed_by: str | None = None
    changed_at: datetime | None = None


# --- olay tüketicisi (HS): DBOS iş akışı adı; abone listesi süreçte (portal-api) -------------------------------
ON_COLLECTION_DELETED = "studio.on_collection_deleted"
EVENTS_CLASS = "studio.events"              # DBOS sınıf adı (ADR-096)
WORKFLOW_CLASSES: Mapping[str, str] = {ON_COLLECTION_DELETED: EVENTS_CLASS}

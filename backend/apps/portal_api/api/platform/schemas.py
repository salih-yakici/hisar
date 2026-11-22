"""platform router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from apps.portal_api.api.schemas import GuardrailAction, SsoConfigOut
from hisar_core.identity import Role
from modules.platform.contract import GROUP_PATH_MAX, GROUP_PATTERN, GROUP_SEGMENT, TenantStatus
from modules.platform.domain.tenant import SLUG_PATTERN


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
    code_exec: bool = True          # kod çalıştırma bu kurulumda açık mı (DP; sunucuda gVisor doğrulanana kadar kapalı)
    browser: bool = False           # web tarayıcısı (TA, ADR-078): sandbox + BROWSER_ENABLED
    semantic_guard: bool = False    # anlamsal koruyucu bu kurulumda çalışıyor mu (AK; yalnızca GPU sunucusunda)


class MeOut(BaseModel):
    email: str
    email_verified: bool
    tenant: TenantOut | None
    role: Role | None
    permissions: list[str] = []        # etkin izinler (YT, ADR-092): ön yüz düğmeleri izne göre
    signup: SignupOut | None
    features: FeaturesOut = FeaturesOut()
    currency: str = "TRY"             # fiyat, bütçe ve harcama birimi (models.toml [pricing], ADR-030)


class TenantLimitsOut(BaseModel):
    """Kurumun etkin kısıtlarının tamamı (`limits.toml` + kurum istisnası; anahtar = kısıt adı). Ön yüzün okuduğu
    kısıtlar adıyla sözleşmede; kalanlar aynı nesnede ek alan."""
    model_config = ConfigDict(extra="allow")
    __pydantic_extra__: dict[str, int]
    assistant_prompt_max_chars: int     # asistan sihirbazının talimat sınırı
    resource_groups_max: int            # YT3 K11: kaynak başına kademe başına grup (grup seçici)
    group_depth_max: int                # YT3 K11: grup ağacının derinliği (Ayarlar › Gruplar)
    group_sso_rules_max: int            # YT3 K11: grubun SSO kuralında koşul (VE)


class TenantMeOut(TenantOut):
    limits: TenantLimitsOut
    question_insights: bool = False   # soru konuları açık (ADR-033): sohbette çalışana bilgi notu
    general_assistant: bool = True    # genel asistan açık (ADR-037): Sohbet ekranında seçilebilir
    timezone: str = Field(description="Kurumun saat dilimi (IANA); ayarlanmamışsa kurulum varsayılanı (DZ3 A5)")


class TimezoneIn(BaseModel):
    timezone: str | None = Field(default=None, max_length=64,
                                 description="IANA adı (Bölge/Şehir); boş → kurulum varsayılanı")


class TimezoneOut(BaseModel):
    timezone: str


class UserOut(BaseModel):
    id: UUID
    email: str
    role: Role
    groups: list[str]
    permissions: list[str] = Field(description="Etkin izinler (Keycloak'ın izdüşümü, kapsananlar dahil)")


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


class ChangeItemOut(BaseModel):
    field: str
    before: str
    after: str


class ChangeActionOut(BaseModel):
    """`agent_action` isteğinin işlemi (KK-B): onaylayan kartta tam hâlini görür (okunur alanlar, kod bloğu)."""
    assistant: str
    connection: str
    connection_name: str
    catalog: str | None = None
    tool: str
    arguments: dict


class ChangeRequestOut(BaseModel):
    """Dört göz isteği (ADR-052). Dondurulmuş içerik (payload) dönmez; özet döner — asistan işleminde (KK-B)
    onaylanacak işlemin kendisi `action`'da (onaylayan neyi onayladığını tam görmeli)."""
    id: UUID
    kind: Literal["assistant_publish", "assistant_promote", "mcp_write_tools", "skill_publish", "tool_rules",
                  "publish_rules", "task_autonomy", "agent_action", "resource_delete"]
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
    action: ChangeActionOut | None = None


class ChangeDecisionIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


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


class SsoEnabledIn(BaseModel):
    enabled: bool


# --- Kurum rolleri, grupları ve "neden yetkili" (YT2) ---------------------------------------------------------------
ROLE_KEY = r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$"
GROUP_NAME = rf"^{GROUP_SEGMENT}$"


class PermissionOut(BaseModel):
    name: str
    module: str = Field(description="İznin modülü (adın ilk parçası); ekranda gruplama")
    description: str = Field(description="Türkçe açıklama; arayüzde çeviri anahtarı")
    system_roles: list[str] = Field(description="Bu izni varsayılan olarak taşıyan sistem rolleri")


class RoleOut(BaseModel):
    key: str = Field(description="Sistem rolünde owner | admin | member, kurum rolünde anahtar")
    name: str = Field(description="Keycloak adı: rol:owner, rol:k-<anahtar>")
    display_name: str
    description: str
    system: bool = Field(description="Sistem rolü: değiştirilemez, silinemez")
    permissions: list[str]


class RoleCreateIn(BaseModel):
    key: str = Field(pattern=ROLE_KEY)
    display_name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    permissions: list[str] = Field(default_factory=list, max_length=200)


class RoleUpdateIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    permissions: list[str] = Field(default_factory=list, max_length=200)


class AccessPersonOut(BaseModel):
    id: UUID
    email: str | None = Field(description="Kurumdan çıkmış kişide boş")


class AccessEventOut(BaseModel):
    """Erişim geçmişi satırı (EG). `action` olay adı; `user.access_changed`'de `cause` nedeni (role.granted, login,
    sso_login, reconcile …), izin / grup farkı. `via` rol (`rol:…`) ya da grup adı."""
    id: int
    at: datetime
    action: str
    cause: str | None = None
    actor: AccessPersonOut | None = Field(description="İşlemi yapan; sistemse boş")
    target: AccessPersonOut | None = Field(description="Etkilenen kişi; rol / grup olayında boş olabilir")
    via: str | None = None
    permissions_added: list[str] = []
    permissions_removed: list[str] = []
    groups_added: list[str] = []
    groups_removed: list[str] = []
    roles_added: list[str] = []
    roles_removed: list[str] = []
    role: str | None = None
    from_role: str | None = None


class RoleAssignmentsOut(BaseModel):
    users: list[UserOut]
    groups: list[str]


class GroupOut(BaseModel):
    name: str = Field(description="Grubun ağaçtaki yolu (departman/finans); kök grupta adı")
    parent: str | None = Field(description="Üst grubun yolu; kök grupta yok")
    roles: list[str] = Field(description="Gruba verilen kurum rollerinin anahtarları (üst grubun rolleri de iner)")


class GroupCreateIn(BaseModel):
    name: str = Field(pattern=GROUP_NAME, description="Tek segment; alt grup için `parent`")
    parent: str | None = Field(default=None, pattern=GROUP_PATTERN, max_length=GROUP_PATH_MAX,
                               description="Üst grubun yolu; verilirse grup onun altında açılır (group_depth_max)")


class GroupRolesIn(BaseModel):
    roles: list[str] = Field(max_length=100, description="Kurum rolü anahtarları; grubun rolleri bunlar olur")


class SsoConditionIO(BaseModel):
    claim: str = Field(min_length=1, max_length=200, description=(
        "Sağlayıcının talebi / özniteliği (department, title, onaylı grup talebi …); OIDC'de `.` iç içe talep"))
    value: str = Field(min_length=1, max_length=200, description="Tam eşleşme; `*` joker (Finans*, *@kurum.com)")


class SsoRuleIO(BaseModel):
    conditions: list[SsoConditionIO] = Field(min_length=1, max_length=20, description=(
        "Hepsi uymalı (VE); en çok group_sso_rules_max"))


class GroupSsoOut(BaseModel):
    available: bool = Field(description="Kurumun canlı SSO'su Keycloak'ta; değilse eşleme yazılamaz")
    claim: str | None = Field(description="Sağlayıcının onaylı grup talebi (eşleşen değerin arandığı talep)")
    values: list[str] = Field(description="Onaylı grup talebinde tek koşullu, jokersiz kuralların değerleri (YT2)")
    max_values: int = Field(description="Grup başına en çok SSO kuralı (kısıt group_sso_values_max)")
    rules: list[SsoRuleIO] = Field(description="Bütün kurallar: birine uyan SSO girişi gruba girer (VEYA)")
    max_conditions: int = Field(description="Kuralda en çok koşul (kısıt group_sso_rules_max)")


class GroupSsoIn(BaseModel):
    """`rules` ya da `values`'tan biri: `rules` eşlemenin tamamı; `values` (YT2) yalnızca onaylı grup talebindeki tek
    koşullu kuralları değiştirir, öznitelik kurallarına dokunmaz."""
    rules: list[SsoRuleIO] | None = Field(default=None, max_length=200)
    values: list[str] | None = Field(default=None, max_length=200, description="Sağlayıcının grup değerleri (YT2)")


class GrantOut(BaseModel):
    role: str = Field(description="Bileşik rolün Keycloak adı")
    key: str
    group: str | None = Field(description="Grup üzerinden geldiyse grubun adı")
    default: bool = Field(description="Realm'in varsayılan rolünden")


class PermissionSourceOut(BaseModel):
    role: str = Field(description="İzni veren rol (ya da doğrudan verilmiş izin rolü)")
    group: str | None
    default: bool
    implied_by: str | None = Field(description="Kapsayan izin (ör. x.manage → x.view)")


class PermissionAccessOut(BaseModel):
    name: str
    sources: list[PermissionSourceOut]


class ResourceAccessOut(BaseModel):
    kind: Literal["assistant", "collection", "installation", "connection", "voice"]
    id: str = Field(description="Kaydın kimliği (kurulu ajanda kısa ad)")
    name: str
    level: Literal["use", "view", "edit", "delete"] = Field(description="Grup üzerinden en yüksek kademe")
    via: list[str] = Field(description="Kademeyi veren gruplar (kişinin etkin grupları; üst grup alt gruba iner)")


class UserAccessOut(BaseModel):
    roles: list[GrantOut]
    groups: list[str]
    permissions: list[PermissionAccessOut]
    resources: list[ResourceAccessOut] = Field(default_factory=list, description=(
        "YT3: grup üzerinden kullandığı / gördüğü / düzenlediği / sildiği kaynaklar; modül izni ve herkese açık "
        "kaynaklar burada yok"))

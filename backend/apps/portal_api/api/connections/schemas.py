"""connections router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from apps.portal_api.api.schemas import ApiAuth, OutModel
from modules.connections.contract import (
    ApiSourceKind,
    ConnectionKind,
    ConnectionStatus,
    HealthSource,
    HealthStatus,
    IdentityMode,
    OperationKind,
    ProvisionStatus,
    RuleOutcome,
)


class ToolRuleConditionIO(OutModel):
    field: str = Field(min_length=1, max_length=120)
    op: Literal["eq", "neq", "contains", "not_contains", "starts_with", "in", "not_in", "lte", "gte", "exists",
                "missing", "matches"]
    value: str | list[str] | None = None


class ToolRuleIn(BaseModel):
    """Kurum kuralı (ADR-049): bağlantının aracı (ya da "*") + koşullar (hepsi) + sonuç; ilk eşleşen karar verir."""
    name: str = Field(min_length=1, max_length=80)
    connection: str = Field(min_length=3, max_length=40)
    tool: str = Field(default="*", min_length=1, max_length=200)
    conditions: list[ToolRuleConditionIO] = Field(default_factory=list[ToolRuleConditionIO], max_length=10)
    effect: Literal["allow", "approve", "deny", "auto", "second"]
    message: str = Field(default="", max_length=300)
    assistants: list[str] = Field(default_factory=list[str], max_length=100)
    channels: list[Literal["portal", "api", "embed", "preview", "eval", "task", "voice"]] = Field(
        default_factory=list[Literal["portal", "api", "embed", "preview", "eval", "task", "voice"]])
    enabled: bool = True
    # `second` (dört göz): onaylayabilecek yöneticiler (kullanıcı kimliği); boş = isteyenden başka herhangi biri
    approvers: list[UUID] = Field(default_factory=list[UUID], max_length=20)


class ToolRuleOut(ToolRuleIn, OutModel):
    id: UUID
    position: int
    warnings: list[str] = Field(default_factory=list[str])   # yalnızca kayıt yanıtında: alan şemada yok vb.


class ToolRulesOrderIn(BaseModel):
    ids: list[UUID] = Field(max_length=500)


class ToolRuleTestIn(BaseModel):
    connection: str = Field(min_length=3, max_length=40)
    tool: str = Field(min_length=1, max_length=200)
    arguments: dict[str, Any] = Field(default_factory=dict)
    assistant: str = ""
    channel: Literal["portal", "api", "embed", "preview", "eval", "task", "voice"] = "portal"
    draft: ToolRuleIn | None = None         # düzenlenen (kaydedilmemiş) kural da hesaba katılır
    draft_id: UUID | None = None


class ToolRuleTestOut(OutModel):
    # None: hiçbir kural eşleşmedi (karar değişmez)
    effect: Literal["allow", "approve", "deny", "auto", "second"] | None
    rule_id: UUID | None
    rule_name: str | None
    message: str | None


class McpCatalogOut(OutModel):
    slug: str
    name: str
    vendor: str
    category: str
    hosting: Literal["on-prem", "cloud"]
    data_leaves: bool
    connectable: bool
    auth: Literal["none", "bearer", "api_key", "basic", "oauth"]
    description: str
    url: str | None
    context_label: str | None = None          # bağlantı bağlamı alanının etiketi (ör. Atlassian site adresi)
    context_placeholder: str | None = None
    context_required: bool = False
    logo: str | None = None                   # /mcp-logos/<dosya> (portalın kendi adresinden)
    skills: list[str] = Field(default_factory=list[str])   # bu bağlantıyla önerilen skill'ler (şablon hazırlığı)


class McpOAuthClientIn(BaseModel):
    """Yöneticinin girdiği OAuth istemcisi; adresler boşsa keşiften."""
    client_id: str = Field(min_length=1, max_length=300)
    client_secret: str | None = Field(default=None, max_length=2000)
    authorization_endpoint: str | None = Field(default=None, max_length=500)
    token_endpoint: str | None = Field(default=None, max_length=500)
    scopes: list[str] = Field(default_factory=list[str], max_length=30)


class McpConnectIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    catalog_slug: str | None = Field(default=None, max_length=60)
    url: str | None = Field(default=None, max_length=300)
    auth: Literal["none", "bearer", "api_key", "basic"] = "bearer"
    secret: str | None = Field(default=None, max_length=4000)   # basic: "kullanıcı:anahtar"
    context: str | None = Field(default=None, max_length=1000)  # asistanlara verilen bağlantı bilgisi
    identity_mode: IdentityMode = IdentityMode.TENANT  # ADR-072
    oauth_client: McpOAuthClientIn | None = None                # DCR desteklemeyen sistem (K4)


class McpOAuthStartIn(BaseModel):
    connection_id: UUID | None = None
    connection_slug: str | None = Field(default=None, max_length=40)   # sohbetteki "hesabını bağla" kartı
    return_to: str | None = Field(default=None, max_length=300)


class McpOAuthStartOut(OutModel):
    authorize_url: str


class McpMyLinkOut(OutModel):
    """Bağlı hesaplarım (KK3): kullanıcı / karma kip bağlantı ve kullanıcının bağlanma zamanı (bağlı değilse boş)."""
    connection_id: UUID
    slug: str
    name: str
    identity_mode: IdentityMode
    linked_at: datetime | None


class McpRevokedOut(OutModel):
    count: int


class ApiOperationHealthOut(OutModel):
    """Bağlantının (`source` boş) ya da REST ucunun son görülen durumu."""
    status: HealthStatus
    reason: str | None                    # kısa kod (docs/03 › Bağlantı sağlığı)
    latency_ms: int | None
    checked_at: datetime | None
    source: HealthSource | None


class McpConnectionOut(OutModel):
    id: UUID
    slug: str
    name: str
    catalog_slug: str | None
    url: str
    hosting: Literal["on-prem", "cloud"]
    status: ConnectionStatus
    review_note: str | None
    enabled_tools: list[str]
    write_tools: list[str] = Field(default_factory=list[str])   # onaylı yazma (ADR-040)
    context: str | None = None                             # asistanlara verilen bağlantı bilgisi
    created_at: datetime
    reviewed_at: datetime | None
    kind: ConnectionKind = ConnectionKind.MCP
    identity_mode: IdentityMode = IdentityMode.TENANT   # ADR-072
    linked_users: int | None = None                                # kullanıcı / karma kipte bağlı kişi sayısı
    allowed_groups: list[str] = Field(default_factory=list[str])        # kullanabilen gruplar (YT3 K9); boş = herkes
    # LiteLLM sunucusu kuruluyor | hazır | kurulamadı (DZ3 A3); `provisioning`te ön yüz listeyi yoklar
    provision_status: ProvisionStatus = ProvisionStatus.READY
    # Son görülen durum (ARC). REST'te uçlarından türetilir; uçları okumayan yanıtlarda (araç seçimi, bağlam …) null
    health: ApiOperationHealthOut | None = None
    operation_count: int | None = None                              # yalnızca REST

    @model_validator(mode="after")
    def _underived_health_is_unknown(self) -> Self:
        if self.kind == ConnectionKind.API and self.operation_count is None:
            self.health = None
        return self


class OperationHealthOut(OutModel):
    name: str
    health: ApiOperationHealthOut


class SkippedOperationOut(OutModel):
    name: str
    reason: str                           # example_missing | example_invalid


class ConnectionCheckOut(OutModel):
    connection: McpConnectionOut
    operations: list[OperationHealthOut]            # REST: bütün uçların şimdiki durumu; MCP'de boş
    skipped: list[SkippedOperationOut]              # örnek değeri olmadığı için çağrılmayan uçlar
    unfinished: int                                 # süre yetmediği için denenmeyen uç sayısı (durumları değişmedi)
    measured: bool                                  # false: geçit sonuç bildirmedi, bağlantının durumu değişmedi


ApiParamType = Literal["string", "integer", "number", "boolean", "array"]
ApiListItemType = Literal["string", "integer", "number"]
ApiExample = str | bool | int | float


class ApiParamIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    location: Literal["path", "query"] = Field(alias="in")
    # array: yalnızca sorguda, yinelenen anahtar (en çok 50 değer). Düzenlemede `null`: formun gösteremediği şema
    # (`ApiParamOut.type` boş) olduğu gibi kalsın
    type: ApiParamType | None = "string"
    items: ApiListItemType | None = None        # listede öğe türü; yoksa string
    required: bool = False
    description: str = Field(default="", max_length=300)
    # Sağlık denetiminin örnek değeri: skaler, parametrenin türünde, ≤ 200 karakter. Modele ve araç şemasına gitmez
    example: ApiExample | None = None

    model_config = {"populate_by_name": True}


class ApiOperationUpdateIn(BaseModel):
    """Ucun yeni hâli (tamamı). Ad değiştirilemez: anlam değişince sunucu yeni ad verir. `kind` yoksa ve yöntem aynıysa
    sınıf korunur."""
    method: Literal["get", "head", "post", "put", "patch", "delete"]
    path: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=1000)
    params: list[ApiParamIn] = Field(default_factory=list[ApiParamIn], max_length=100)
    body: dict[str, Any] | None = None
    body_required: bool = False
    kind: OperationKind | None = None


class ApiManualOperationIn(ApiOperationUpdateIn):
    """Elle uç: model aracı açıklamadan seçer (≥ 40 karakter, docs/07)."""
    name: str | None = Field(default=None, max_length=64)


class ApiSourceIn(BaseModel):
    kind: ApiSourceKind
    spec_text: str | None = Field(default=None, max_length=2_000_000)
    spec_url: str | None = Field(default=None, max_length=500)
    operations: list[ApiManualOperationIn] = Field(default_factory=list[ApiManualOperationIn], max_length=200)


class ApiParamOut(OutModel):
    name: str
    location: Literal["path", "query"]
    type: ApiParamType | None             # None: formun gösteremediği şema (OpenAPI); düzenlemede `null` gönder
    items: ApiListItemType | None = None
    required: bool
    description: str
    example: ApiExample | None = None     # yalnızca `connections.manage`


class ApiOperationOut(OutModel):
    name: str
    method: str
    path: str
    description: str
    kind: OperationKind
    params: list[str]
    has_body: bool
    # Ayrıntı ve kayıt yanıtında dolu; önizlemede yok
    parameters: list[ApiParamOut] | None = None
    body_schema: dict[str, Any] | None = None
    body_required: bool | None = None
    health: ApiOperationHealthOut | None = None


class ApiOperationRuleOut(OutModel):
    """Adı bırakılan uca bağlı kurum kuralı ve ona ne olduğu."""
    id: UUID
    name: str
    effect: Literal["allow", "approve", "deny", "auto", "second"]
    outcome: RuleOutcome


class ApiOperationSavedOut(OutModel):
    operation: ApiOperationOut
    renamed_from: str | None              # uç yeni ad aldıysa eski (eklemede istenen) ad
    rules: list[ApiOperationRuleOut]
    warnings: list[str]                   # girdide olmayan alana bakan kurallar


class ApiOperationRemovedOut(OutModel):
    name: str
    rules: list[ApiOperationRuleOut]


class ApiPreviewOut(OutModel):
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
    kinds: dict[str, OperationKind] = Field(default_factory=dict[str, OperationKind])       # yalnızca daraltma
    context: str | None = Field(default=None, max_length=1000)


class ApiDetailOut(OutModel):
    connection: McpConnectionOut
    auth: ApiAuth
    auth_name: str | None
    source: ApiSourceKind
    spec_title: str | None
    spec_version: str | None
    operations: list[ApiOperationOut]


class ApiCredentialsIn(BaseModel):
    auth: ApiAuth
    auth_name: str | None = Field(default=None, max_length=64)
    secret: str | None = Field(default=None, max_length=4000)


class ApiTryIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ApiTryOut(OutModel):
    text: str                   # yanıtın ilk kısmı (loglanmaz)
    is_error: bool


class McpToolOut(OutModel):
    name: str
    title: str | None
    description: str
    read_only: bool
    destructive: bool = False
    schema_tokens: int = 0            # aracın tanımının modele maliyeti (yaklaşık token, her istekte)
    enabled: bool
    write_enabled: bool = False
    input_schema: dict[str, Any] | None = None  # kural düzenleyicisinde alan önerisi (ADR-049)


class McpToolsOut(OutModel):
    connection: McpConnectionOut
    tools: list[McpToolOut]


class McpCredentialsIn(BaseModel):
    auth: Literal["none", "bearer", "api_key", "basic"] | None = None   # yalnızca özel bağlantıda; kartta karttan
    secret: str | None = Field(default=None, max_length=4000)          # basic: "kullanıcı:anahtar"


class McpContextIn(BaseModel):
    context: str | None = Field(default=None, max_length=1000)


class McpToolsIn(BaseModel):
    tools: list[str] = Field(default_factory=list[str], max_length=200)
    write_tools: list[str] | None = Field(default=None, max_length=200)   # yoksa değişmez


class LabelTextOut(OutModel):
    tr: str
    en: str | None = None


class ToolLabelOut(OutModel):
    done: LabelTextOut                    # adım (geçmiş zaman)
    act: LabelTextOut                     # onay kartı başlığı
    arg: str | None = None                # metindeki {{value}} bu bağımsız değişkenden


class CardLabelsOut(OutModel):
    tools: dict[str, ToolLabelOut]
    fields: dict[str, LabelTextOut]


class ToolLabelsOut(OutModel):
    """Katalogdaki okunur adlar (adım ve onay kartı); kart anahtarı adımın `catalog` alanı."""
    fields: dict[str, LabelTextOut]       # her sisteme ortak alan adları
    technical: list[str]                  # onay kartında katlanan teknik alanlar
    cards: dict[str, CardLabelsOut]

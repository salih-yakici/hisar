"""ops router'larının şemaları (M6 adım 6; ortak olanlar `apps/shared/api/`)."""
from datetime import date, datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field

from apps.shared.api.schemas import MetricsOut, NamedUsageOut, OutModel, SsoConfigOut, UsageDayOut
from apps.shared.api.templates import TemplateOut
from modules.inference.contract import Model, ModelCatalog, ModelKind, ModelState
from modules.platform.contract import TenantStatus
from modules.platform.domain.sso import SsoLabel, SsoStatus


class OpsMeOut(BaseModel):
    email: str
    currency: str
    roles: list[str] = []           # konsol rolleri: platform-operator, catalog-editor (SK)


class OpsTenantOut(BaseModel):
    tenant_id: UUID
    slug: str
    name: str
    status: TenantStatus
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
    hint: str = ""                    # ne işe yarar (limits.toml yorumu)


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
    kind: ModelKind
    aliases: list[str]                # aynı fiyatı taşıyan adlar (ör. hisar-judge)
    price_in: float                   # LİSTE fiyatı, 1M girdi tokeni (kurum fiyatı = liste × çarpan)
    price_out: float                  # LİSTE fiyatı, 1M çıktı tokeni
    initial_in: float                 # models.toml başlangıç değeri
    initial_out: float
    last_change: OpsPriceChangeOut | None    # None → models.toml fiyatı geçerli


class OpsPricesOut(BaseModel):
    currency: str
    models: list[OpsModelPriceOut]


class OpsModelOut(OutModel):
    """Katalogdaki model (salt okunur, ADR-026 eki): açık, beklemede ya da emekli."""
    model: str                        # dışarıya görünen ad, ör. hisar-qwen3.8-27b
    key: str                          # models.toml anahtarı
    kind: ModelKind
    state: ModelState
    customer: bool
    roles: list[str]                  # modele bağlı roller (yalnızca açık model)
    aliases: list[str]                # rol takma adları, ör. hisar-judge
    gpu_share: float | None           # vLLM GPU bellek payı; ollama, emekli model → None
    context: int | None               # bağlam (token); ses ve emekli model → None
    replacement: str | None           # emekli müşteri modelinde yerine geçen ad
    retired_on: date | None

    @classmethod
    def row(cls, catalog: ModelCatalog, m: Model) -> Self:
        roles = [role for role, bound in catalog.roles.items() if bound.key == m.key]
        retired = m.state == ModelState.RETIRED
        share = m.spec.get("gpu_share")
        return cls.of(m, model=m.name, roles=roles, aliases=[catalog.aliases[r] for r in roles if r in catalog.aliases],
                      gpu_share=None if retired or share is None else float(share), context=m.context or None)


class OpsModelsOut(OutModel):
    """`GET /ops/models`: önce açık modeller, sonra beklemedeki ve emekli olanlar; pay toplamı yalnızca açıklardan."""
    backend: str                      # MODEL_BACKEND: vllm | ollama
    share_total: float                # ModelCatalog.gpu_share_total (tek hesap)
    models: list[OpsModelOut]

    @classmethod
    def of(cls, view: object, /, **changed: object) -> Self:
        """`view` model kataloğudur; rol ve takma ad modele göre burada ters çevrilir (router ince kalır)."""
        if not isinstance(view, ModelCatalog):
            raise TypeError("OpsModelsOut.of ModelCatalog ister")
        rows = [OpsModelOut.row(view, m) for m in (*view.models.values(), *view.inactive.values())]
        return super().of(view, share_total=view.gpu_share_total, models=rows, **changed)


class OpsPriceIn(BaseModel):
    price_in: float = Field(ge=0, le=1_000_000)
    price_out: float = Field(ge=0, le=1_000_000)
    reason: str = Field(min_length=3, max_length=300)


class OpsSsoRowOut(BaseModel):
    tenant_slug: str
    tenant_name: str
    protocol: str
    provider: str
    domain: str
    status: SsoStatus
    live: bool
    enabled: bool
    submitted_by: str | None
    submitted_at: datetime | None
    updated_at: datetime | None


class OpsSsoDetailOut(BaseModel):
    status: SsoLabel
    config: SsoConfigOut | None
    dns_name: str | None
    dns_value: str | None


class OpsSsoNoteIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)


# --- şablon kataloğu (SK, ADR-080) ---------------------------------------------------------------------------

class OpsTemplateRowOut(BaseModel):
    slug: str
    name: str
    category: str
    source: Literal["builtin", "console"]
    status: Literal["draft", "published", "withdrawn"] | None = None
    latest_version: int | None = None
    audience: Literal["all", "selected"] | None = None
    audience_tenants: int = 0
    tenants: int = 0                # şablondan kurulmuş asistanı olan kurum sayısı (yalnızca sayı)
    assistants: int = 0
    updated_at: datetime | None = None


class OpsTemplateVersionOut(BaseModel):
    version: int
    published_by: str
    published_at: datetime


class OpsTemplateEventOut(BaseModel):
    action: Literal["draft_saved", "published", "audience_changed", "withdrawn"]
    actor: str
    at: datetime
    version: int | None = None
    audience: Literal["all", "selected"] | None = None
    tenants: int | None = None
    reason: str | None = None


class OpsTemplateDetailOut(BaseModel):
    slug: str
    status: Literal["draft", "published", "withdrawn"]
    audience: Literal["all", "selected"]
    audience_tenants: list[str]     # kurum kısa adları
    latest_version: int | None
    created_by: str
    updated_at: datetime
    draft: dict[str, Any]                     # katalog biçimi (form düzenlemesi)
    draft_yaml: str
    card: TemplateOut | None        # taslağın katalog kartı önizlemesi; kurala uymuyorsa yok
    problem: str | None = None
    unpublished_changes: bool
    versions: list[OpsTemplateVersionOut]
    events: list[OpsTemplateEventOut]


class OpsTemplateDraftIn(BaseModel):
    """Taslak: YAML (dosya / yapıştırma) ya da formdan katalog sözlüğü — ikisinden yalnızca biri."""
    yaml: str | None = Field(default=None, min_length=1)
    document: dict[str, Any] | None = None


class OpsTemplateAudienceIn(BaseModel):
    audience: Literal["all", "selected"]
    tenants: list[str] = []


class OpsTemplateWithdrawIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class OpsCapacityOut(BaseModel):
    """Kurumun canlı kapasitesi (ADR-087): kapıda çalışan ve sırada bekleyen kök koşu, eşzamanlı sınır."""
    slug: str
    name: str
    active: int
    waiting: int
    limit: int


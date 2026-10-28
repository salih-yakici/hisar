"""ops router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.schemas import MetricsOut, NamedUsageOut, SsoConfigOut, UsageDayOut


class OpsMeOut(BaseModel):
    email: str
    currency: str
    roles: list[str] = []           # konsol rolleri: platform-operator, catalog-editor (SK)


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

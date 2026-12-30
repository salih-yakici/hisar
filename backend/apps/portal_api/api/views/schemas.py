"""views router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from apps.portal_api.api.conversations.schemas import (
    ChatActionOut,
    ChatPendingActionOut,
)
from apps.portal_api.api.schemas import OutModel
from apps.shared.api.schemas import MetricsOut, NamedUsageOut, UsageDayOut
from modules.harness.contract import Channel, RunDetailState, RunOutcome
from modules.studio.contract import Environment


class UsageOut(OutModel):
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


class EmbedSessionIn(BaseModel):
    assistant: str = Field(min_length=1, max_length=80, description="Asistan kısa adı ya da assistant:<kısa ad>")
    user_groups: list[str] | None = Field(default=None, max_length=20,
                                          description="Verilirse yalnızca bu grupların gördüğü bağlı koleksiyonlar")
    ttl_s: int | None = Field(default=None, ge=60, le=3600)
    environment: Environment | None = Field(default=None, description=(
        "Ortam (ADR-047): test → asistanın test sürümü; verilmezse gömme ayarındaki ortam"))
    user: "EmbedVisitorIn | None" = Field(default=None, description=(
        "Ziyaretçinin kurum içi kimliği (ADR-046): pencerede onaylı yazma yalnızca bu verilirse, onay ve denetimde "
        "bu kimlik görünür"))


class EmbedVisitorIn(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    name: str | None = Field(default=None, max_length=80)


class EmbedSessionOut(OutModel):
    token: str
    expires_at: datetime
    frame_url: str
    assistant: str


class EmbedPreviewOut(OutModel):
    """Portal önizlemesi: pencere adresi (kısa ömürlü belirteç içerir; yalnızca portalda çerçevelenir)."""
    frame_url: str
    expires_at: datetime


class EmbedSessionInfoOut(OutModel):
    assistant_name: str
    expires_at: datetime
    allowed_origins: list[str]
    avatar: str | None = None      # data URL: yüklenmiş WebP ya da hazır avatar SVG (ADR-039)


class EmbedSourceOut(OutModel):
    n: int
    filename: str
    heading_path: list[str]
    page_from: int | None


class EmbedChatOut(OutModel):
    answer: str
    sources: list[EmbedSourceOut]
    pending_action: "ChatPendingActionOut | None" = None   # pencerede onay kartı (ADR-046)
    action: "ChatActionOut | None" = None
    files: list["EmbedFileOut"] = Field(default_factory=list["EmbedFileOut"])


class EmbedFileOut(OutModel):
    """Pencerede indirme: GET /embed/v1/files/{id} (oturum belirteciyle)."""
    id: UUID
    name: str
    size: int


class RunToolOut(OutModel):
    tool: str
    ok: bool
    error: str | None = None


class EndUserUsageOut(OutModel):
    end_user: str
    runs: int
    prompt_tokens: int
    completion_tokens: int
    errors: int
    last_at: datetime | None = None


class UserUsageOut(OutModel):
    """Portal üyesi başına kullanım (KK). `email` boşsa kimlik üyelerde yok (ör. silinmekte olan üye)."""
    user_id: UUID | None = None
    email: str | None = None
    role: str | None = None
    runs: int
    prompt_tokens: int
    completion_tokens: int
    tokens: int
    spend: float                    # yaklaşık: dönemin sohbet modeli token fiyatıyla, kurum fiyatı
    errors: int
    assistants: int
    last_at: datetime | None = None
    month_tokens: int               # bu takvim ayı (kurumun saat dilimi): bütçe çubuğu


class UsersUsageOut(OutModel):
    start: date
    end: date
    users: list[UserUsageOut]
    members: int = 0                # kurumun üye sayısı (benimseme: dönemde kullanan / üye)
    monthly_tokens: int             # kişi başına aylık sınır; 0 = sınırsız
    warn_pct: int


class MyUsageOut(OutModel):
    """Kişinin kendi bu ayki kullanımı (KK): sohbette sınıra yaklaşınca uyarı."""
    month_tokens: int
    monthly_tokens: int
    warn_pct: int


class UsageLimitOut(OutModel):
    key: str
    group: Literal["user_budget", "platform"]
    value: int
    default: int
    min: int | None
    max: int | None
    editable: bool
    set_by: Literal["tenant", "operator"] | None


class ValueTotalsOut(OutModel):
    hours: float                    # tahmini kazanılan süre: iş × dakika / 60
    done: int                       # tamamlanan iş (cevaplanan koşu; değerlendirme / önizleme hariç)
    writes: int                     # bağlı sistemlere yazılan (onaylanıp çalışan) işlem
    rejected: int
    auto_writes: int                # görevin onaysız yazması (kademe 3–4)
    task_runs: int
    liked: int
    disliked: int


class AssistantValueOut(OutModel):
    slug: str
    name: str
    assistant_id: UUID | None = None    # yerleşik asistanda yok (dakika düzenlenmez)
    done: int
    task_runs: int
    people: int
    writes: int
    rejected: int
    liked: int
    disliked: int
    minutes: int                    # bir işin tahmini kazancı (dk)
    custom: bool                    # kurumun girdiği; değilse önerilen varsayılan
    hours: float


class ValueOut(OutModel):
    """Değer raporu (KK-C): asistanların kuruma kazandırdığı; süre tahminidir."""
    start: date
    end: date
    default_minutes: int
    totals: ValueTotalsOut
    previous: ValueTotalsOut
    assistants: list[AssistantValueOut]


class ValueMinutesIn(BaseModel):
    minutes: int | None = Field(default=None, ge=0, le=600)   # None: önerilen varsayılana dön


class RunSummaryOut(OutModel):
    """Koşu izi (ADR-050): içeriksiz koşu satırı."""
    id: UUID
    assistant_slug: str
    assistant_name: str
    channel: Channel
    started_at: datetime
    duration_ms: int
    outcome: RunOutcome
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


class RunPersonOut(OutModel):
    """Koşuyu başlatan ya da onaylayan kurum üyesi (KAY); okurken bulunur, çizelgede yazmaz."""
    id: UUID
    email: str


class RunInnerStepOut(OutModel):
    """Alt görevin / alt asistanın iç adımı: ad, sonuç, süre, sayı (KAY)."""
    id: str | None = None
    tool: str
    ok: bool
    error: str | None = None
    ms: int | None = None
    count: int | None = None
    pending: bool | None = None
    steps: list["RunInnerStepOut"] | None = None


class RunEventOut(OutModel):
    """Zaman çizelgesi olayı: model turu, araç adımı, yeniden deneme, yedek model, arama ön kontrolü (yönlendirici
    kararı), yazma onayı ya da araç sınırı. Girdi / çıktı ve dosya adı yok."""
    k: Literal["model", "tool", "retry", "fallback", "route", "approval", "limit"]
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
    search: bool | None = None        # route: yönlendiricinin kararı (doküman gerekli mi)
    phase: str | None = None          # route: "guard" = kaynak koruması ön kontrolü; routed kararında yok
    # KAY; `limit` olayında `tool` araç, `count` yapılmayan çağrı sayısı
    id: str | None = None             # aracın çağrı kimliği (alt koşuda zincir önekli)
    steps: list[RunInnerStepOut] | None = None
    language: str | None = None       # çalıştırılan kodun dili
    file_count: int | None = None     # üretilen dosyalar: sayısı, türleri, toplam boyutu
    file_types: list[str] | None = None
    file_bytes: int | None = None
    action_id: UUID | None = None     # approval: işlem ve karar
    decision: Literal["approve", "reject", "edit", "respond"] | None = None
    approver: RunPersonOut | None = None     # approval: karar veren üye; bulunamazsa boş
    dropped: int | None = None        # son olayda: tavan aşılınca çizelgeden düşen olay sayısı


class RunDetailOut(RunSummaryOut):
    timeline: list[RunEventOut]
    context_tokens: int
    history_dropped: int
    api_run_id: UUID | None
    # başlatan üye; portal, deneme, değerlendirme ve görev dışındaki kanalda ve kişi çıkarılmışsa boş (KAY)
    started_by: RunPersonOut | None = None


class RunDetailTextOut(OutModel):
    """Maskeli metin: bütün, kısaltılmış ya da güvenle kısaltılamadığı için atılmış (`text` boş)."""
    text: str
    state: Literal["full", "cut", "dropped"]


class RunDetailInputOut(RunDetailTextOut):
    name: str                         # alan yolu (`filter.user`)


class RunDetailStepOut(OutModel):
    """Çizelgedeki adımın ayrıntısı; `id` olayın ya da iç adımın `id`'si. Yazılmayan alan null."""
    id: str
    inputs: list[RunDetailInputOut] | None
    titles: list[RunDetailTextOut] | None       # bulunan doküman ve başlıklar
    files: list[RunDetailTextOut] | None        # üretilen dosyalar
    output: RunDetailTextOut | None
    message: RunDetailTextOut | None            # hata iletisi


class RunDetailContentOut(OutModel):
    """Koşunun maskeli ayrıntısı (KAY, ADR-112): `state` `written` değilse `steps` boş."""
    state: RunDetailState
    steps: list[RunDetailStepOut]
    truncated: bool                   # koşunun toplam sınırına sığmayan metinler yazılmadı
    created_at: datetime | None


class ActivityCellOut(OutModel):
    dow: int                        # 1 Pazartesi – 7 Pazar (kurumun saat dilimi)
    hour: int                       # 0–23
    runs: int


class ChannelDayOut(OutModel):
    day: date
    channel: Channel
    runs: int


class PatternTopicOut(OutModel):
    assistant_slug: str
    assistant_name: str
    label: str                      # konunun temsilci sorusu (maskeli)
    questions: int
    people: int
    not_found: int


class PatternEventOut(OutModel):
    day: date
    kind: Literal["publish"]
    label: str
    ref: str


class UsagePatternsOut(OutModel):
    """Analitik genel bakış desenleri (yeniden tasarım): yoğunluk, kanal, konu, olay işaretleri; içerik yok."""
    start: date
    end: date
    activity: list[ActivityCellOut]
    channels: list[ChannelDayOut]
    topics_enabled: bool
    topics: list[PatternTopicOut]
    events: list[PatternEventOut]

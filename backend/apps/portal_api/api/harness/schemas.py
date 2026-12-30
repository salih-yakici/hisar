"""harness router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from apps.portal_api.api.conversations.schemas import ChatFileOut, ChatSourceOut, StepFieldsOut
from apps.portal_api.api.schemas import OutModel
from modules.harness.contract import AgentRunStatus, DeliveryStatus, WebhookStatus
from modules.harness.services.run_detail_settings import RETENTION_MAX, RETENTION_MIN
from modules.inference.contract import ReasoningEffort


class WebhookIn(BaseModel):
    url: str = Field(min_length=8, max_length=500)
    events: list[Literal["run.requires_action", "run.completed", "run.failed", "voice.call.outcome_recorded"]] = (
        Field(min_length=1, max_length=4))


class WebhookOut(OutModel):
    id: UUID
    url: str
    events: list[str]
    status: WebhookStatus
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


class WebhookCreatedOut(WebhookOut):
    secret: str                     # imza sırrı: yalnızca bir kez döner


class WebhookSecretOut(OutModel):
    secret: str


class WebhookDeliveryOut(OutModel):
    id: UUID
    event: str
    status: DeliveryStatus
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None


# --- Otonom görevler (OT O1, ADR-073) ---------------------------------------------------------------------------
class TaskIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    assistant_id: UUID
    instructions: str = Field(min_length=1, max_length=4000)
    cron: str = Field(min_length=9, max_length=100,
                      description="5 alanlı cron, kurumun saat diliminde (GET /tenants/me); en sık saatte bir")
    notify: Literal["none", "failure", "always"] = "failure"
    level: Literal[0, 1, 2, 3, 4] = 0  # 0 salt okunur · 1 taslak · 2 onaylı · 3–4 yalnızca mevcut kademeyi korumak için
    email_result: bool = False         # TB3: tamamlanan koşunun cevabı (maskeli) sahibine e-postayla; kurum açmalı


class TaskOut(OutModel):
    id: UUID
    name: str
    assistant_id: UUID
    instructions: str
    cron: str
    owner_subject: str
    notify: Literal["none", "failure", "always"]
    enabled: bool
    paused_reason: str | None
    last_run_id: UUID | None
    last_run_at: datetime | None
    created_at: datetime
    level: Literal[0, 1, 2, 3, 4] = 0
    trigger: Literal["none", "signed", "secret_url"] = "none"
    lowered_reason: str | None = None   # kademe 3'ten kendiliğinden inişin nedeni (OT O3)
    email_result: bool = False
    mine: bool = False               # isteyenin kendi görevi (yalnızca sahibi düzenler, onaylar)
    last_run_status: Literal["queued", "running", "requires_action", "completed", "failed"] | None = None
    last_error_code: str | None = None
    failure_streak: int = 0           # son açılıştan beri üst üste hata; `failures_to_pause`'a gelince görev durur
    failures_to_pause: int = 3
    auto_paused: bool = False         # kendiliğinden durdu (elle değil): portal zilinde "Görev durdu"


class TaskRunOut(OutModel):
    id: UUID
    status: AgentRunStatus
    created_at: datetime
    duration_ms: int | None
    answer: str | None
    error_code: str | None
    steps: int
    proposed: list[dict[str, Any]] = []        # kademe 1: kuru çalışan yazma işlemleri {tool, arguments}
    auto: list[str] = []             # kademe 3: görevin kendisi yaptığı yazmalar (adım adı)


class TaskStepOut(StepFieldsOut):
    """Görev koşusunun adımı: sohbet adımının alanları + görevde doğan iki alan; iç içe adımlar da bu tiple
    (DZ5 adım 5)."""
    running: bool = False            # süren alt görev (task_transcript); `pending` (onay bekleyen yazma) değil
    auto: bool = False               # görevin kendisi yaptığı, kurala uyan onaysız yazma (OT O3, kademe 3)
    steps: list["TaskStepOut"] = Field(default_factory=list["TaskStepOut"])


class TaskTranscriptOut(OutModel):
    status: AgentRunStatus
    steps: list[TaskStepOut] = []    # araç adımları (`arguments`, iç içe `steps`, sürende `running`)
    answer: str | None = None
    files: list[ChatFileOut] = []
    error_code: str | None = None
    sources: list[ChatSourceOut] = []   # cevaptaki [n] atıflarının kaynakları (sohbetteki gibi)


class TasksStoppedOut(OutModel):
    count: int


class TaskApprovalOut(OutModel):
    """Onay kutusu (OT O2): görevin onay bekleyen işlemi; argümanlar sahibinin kendi verisi."""
    run_id: UUID
    task_id: UUID
    task_name: str
    action_id: UUID
    connection: str
    tool: str
    arguments: dict[str, Any]
    expires_at: datetime | None
    since: datetime
    four_eyes: bool = False             # kurum kuralı ikinci onay istedi (KK-B): onaylanınca koşu kendiliğinden sürer
    outcome_unknown_before: bool = False    # aynı aracın önceki yazmasına cevap gelmedi, yapılmış olabilir (CY2)


class TaskTriggerIn(BaseModel):
    mode: Literal["signed", "secret_url", "none"]


class TaskTriggerOut(OutModel):
    """İmza sırrı ya da gizli adres yalnızca bu yanıtta (OT O2)."""
    mode: Literal["signed", "secret_url", "none"]
    url: str | None = None
    secret: str | None = None


class TaskEventOut(OutModel):
    event_id: UUID


class TaskGateCheckOut(OutModel):
    key: Literal["rules", "eval", "cases", "identity", "history", "org"]
    ok: bool
    detail: str


class TaskAutonomyOut(OutModel):
    """Kademe 3'ün kapısı (OT O3): satırlar; hepsi tutarsa sahibi dört göz isteği açabilir."""
    target_level: Literal[3, 4] = 3          # kapının hedefi: görev < 3 ise 3, 3–4 ise 4
    checks: list[TaskGateCheckOut]
    passed: bool
    pending_request_id: UUID | None = None   # bekleyen kademe 3 isteği (geri çekme: /change-requests/{id}/withdraw)


class TaskAutonomyIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)
    level: Literal[3, 4] = 3


class TaskSettingsIn(BaseModel):
    full_autonomy: bool


class TaskSettingsOut(OutModel):
    """Kurumun görev ayarı (OT O4): tam otonomi izni (yalnızca owner değiştirir) ve platformun izni."""
    full_autonomy: bool
    platform_allows: bool
    lowered: int = 0                          # kapatınca kademe 3'e inen görev sayısı


class TaskLimitOut(OutModel):
    """Kurumun görev ayarı (OT O4 §10): değer, varsayılan, platform aralığı, kurum değiştirebilir mi, kimin koyduğu."""
    key: str
    group: Literal["level3", "level4", "guard", "email", "platform"]
    value: int
    default: int
    min: int | None
    max: int | None
    editable: bool
    set_by: Literal["tenant", "operator"] | None


class TaskLimitsOut(OutModel):
    limits: list[TaskLimitOut]
    autonomous_tasks: int                    # kademe 3–4'teki görev: eşik sıkılaşınca tetikte inebilir


class TaskLimitIn(BaseModel):
    value: int = Field(ge=0)
    reason: str | None = Field(default=None, max_length=300)


class TaskLimitResetIn(BaseModel):
    reason: str | None = Field(default=None, max_length=300)


class ToolLimitOut(OutModel):
    """Kurumun araç sınırı (DYS): bir cevapta toplam ya da aynı araç. `min` / `max` kurumun aralığı; operatör dışına
    çıkabilir (0 = sınırsız)."""
    key: str
    value: int
    default: int
    min: int
    max: int
    editable: bool
    set_by: Literal["tenant", "operator"] | None


class WebSearchSettingsOut(OutModel):
    """Kurumun web araması ayarı (WA, ADR-107): açık mı, bu kişi değiştirebilir mi, kimin koyduğu; aylık sınır
    operatörün (0 = sınırsız). Kurulumda açık olup olmadığı `/auth/me` `features.web_search`."""
    allowed: bool
    editable: bool
    set_by: Literal["tenant", "operator"] | None
    monthly_limit: int


class WebSearchSettingsIn(BaseModel):
    allowed: bool
    reason: str | None = Field(default=None, max_length=300)


class RunDetailSettingsOut(OutModel):
    """Kurumun koşu ayrıntısı ayarı (KAY, ADR-112). Kurulumda açık olup olmadığı `/auth/me` `features.run_detail`."""
    allowed: bool
    retention_days: int
    retention_min: int
    retention_max: int


class RunDetailSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed: bool
    retention_days: int = Field(ge=RETENTION_MIN, le=RETENTION_MAX)
    reason: str | None = Field(default=None, max_length=300)


class TaskWeeklyOut(OutModel):
    """Son 7 gün (OT O4): görevlerin kendisi yaptığı işlem, başarısız, kademe inişi."""
    auto_writes: int
    failed: int
    lowered: int


class MemoryOut(OutModel):
    """Belleğin bir notu (AM5): kullanıcının kendi notu (hangi asistanda) ya da asistan belleği."""
    key: str
    note: str
    updated_at: datetime
    assistant: str | None = None


class MemoryIn(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class MemorySettingsIn(BaseModel):
    """`general_chat` verilmezse kayıttaki değer korunur (GY)."""
    off: bool
    general_chat: bool | None = None


class MemorySettingsOut(OutModel):
    """Kişinin saklı bellek tercihi: `off` bütün kullanıcı notları kapalı; `general_chat` genel sohbette kullanıcı
    notu açık (varsayılan kapalı; kurumun genel sohbet bellek anahtarı da açık olmalı, GY)."""
    off: bool
    general_chat: bool | None = None


class ChatPreferencesIn(BaseModel):
    """Kişinin genel sohbet tercihi (GDS). Genel sohbetin rolünün modelinin listesinde olmayan 422
    (`field: reasoning_effort`); null (ya da yok) → kurumun seçimi."""
    reasoning_effort: ReasoningEffort | None = None


class ChatPreferencesOut(OutModel):
    reasoning_effort: ReasoningEffort | None     # null → kurumun seçimi


class TaskMemoryOut(OutModel):
    """Görev belleğinin bir kaydı (OT O4): görevin kendi kaydettiği not."""
    key: str
    note: str
    updated_at: datetime


class TaskDecisionIn(BaseModel):
    decision: Literal["approve", "reject", "edit", "respond"]
    args: dict[str, Any] | None = None
    message: str | None = Field(default=None, max_length=500)


class SecondApprovalIn(BaseModel):
    note: str | None = Field(default=None, max_length=300)


class SecondApprovalOut(OutModel):
    """Asistan işleminin ikinci onayı (KK-B): isteyenin kartı. `approvers`: onaylayabilecek yöneticilerin e-postası."""
    state: Literal["none", "pending", "approved", "rejected", "withdrawn", "expired", "stale", "closed"]
    approvers: list[str]
    request_id: UUID | None = None
    decided_by: str | None = None
    note: str | None = None
    decided_at: datetime | None = None

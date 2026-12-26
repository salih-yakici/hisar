"""harness'ın otonom görev portları (OT O1–O3, ADR-073/075): görev deposu, zamanlayıcı, koşu başlatıcı, onaysız
yazma kaydı, portalın görev işlemi birimi."""
from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from hisar_core.jobs import Jobs
from hisar_core.limits import Limit, LimitsService
from modules.connections.contract import McpLookup, ToolRuleLookup
from modules.evaluation.contract import EvalRecords
from modules.harness.domain.four_eyes import FourEyesAction, WriteOutcome
from modules.harness.domain.tasks import AgentTask, TaskApproval, TaskDraft, TaskRun, TaskRunRecord
from modules.platform.contract import Approvals, AuditLog, Members, TenantAccount
from modules.studio.contract import AssistantLookup


class TaskAutonomy(Protocol):
    """Görevin onaysız yazmaları (OT O3, ADR-075): bütçe ve tekrar koruması, kayıt, hata → kademe inişi."""

    async def blocked(self, tenant_id: UUID, task_id: UUID, run_id: UUID, digest: str, per_run: int, per_day: int,
                      dedupe_h: int) -> str | None:
        """Onaysız yapılamıyorsa neden kodu (yazma onaya düşer): over_run | over_day | duplicate."""
        ...

    async def record(self, tenant_id: UUID, task_id: UUID, run_id: UUID, connection: str, tool: str, digest: str,
                     subject: str, assistant: str) -> UUID: ...

    async def finish(self, tenant_id: UUID, task_id: UUID, write_id: UUID, *, ok: bool | None, failures_to_lower: int,
                     answer_s: int) -> bool:
        """Sonuç (`None`: cevap gelmedi, satır boş kalır); üst üste hata sınıra ulaştıysa görev kademe 2'ye iner (True).
        Başka yazmanın boş satırı yalnız `answer_s`'ten (araç süresi) eskiyse hata sayılır: süren yazma sayılmaz."""
        ...

    async def unknown(self, tenant_id: UUID, task_id: UUID, run_id: UUID, connection: str, tool: str, digest: str,
                      dedupe_h: int, since: datetime) -> bool:
        """Cevapsız yazma (CY2): son `dedupe_h` saatte aynı işlem ya da bu koşuda, yürütmenin başından (`since`) önce,
        aynı araç."""
        ...

    async def recorded(self, tenant_id: UUID, task_id: UUID, run_id: UUID, digest: str,
                       since: datetime) -> WriteOutcome | None:
        """Koşunun `since`'ten önce onaysız yaptığı aynı işlemin sonucu; boş satır `no_reply`, satır yoksa None."""
        ...




class TaskRepository(Protocol):
    async def all(self) -> list[AgentTask]: ...
    async def get(self, task_id: UUID) -> AgentTask | None: ...
    async def create(self, draft: TaskDraft, owner_subject: str) -> AgentTask: ...
    async def update(self, task_id: UUID, draft: TaskDraft) -> AgentTask | None: ...
    async def delete(self, task_id: UUID) -> None: ...
    async def set_enabled(self, task_id: UUID, *, enabled: bool, reason: str | None) -> None: ...
    async def run_record(self, task_id: UUID, run_id: UUID) -> TaskRunRecord | None: ...

    async def memory(self, task_id: UUID) -> list[tuple[str, str, datetime]]:
        """Görev belleğinin kayıtları (anahtar, not, güncellenme; OT O4)."""
        ...

    async def forget(self, task_id: UUID, key: str | None = None) -> int: ...

    async def full_autonomy(self) -> bool:
        """Kurumun tam otonomi (kademe 4) izni (OT O4)."""
        ...

    async def set_full_autonomy(self, *, on: bool, actor: str) -> None: ...

    async def autonomy_history(self, task_id: UUID, days: int, answer_s: int) -> tuple[datetime | None, int, int, int]:
        """Kademe 4 kapısı (OT O4): (kademe 3'e son çıkış, son `days` günde iniş sayısı, onaysız yazma, başarısız).
        Başarısız: hata dönen ya da `answer_s`'te (araç süresi) cevap gelmeyen (CY2)."""
        ...

    async def weekly(self, owner_subject: str | None, answer_s: int) -> list[tuple[str, int, int, int]]:
        """Son 7 gün sahibine göre (sahibi, onaysız yazma, başarısız, iniş; OT O4). Başarısız kapıdakiyle aynı."""
        ...

    async def reset_thread(self, task_id: UUID, *, runs: bool = False) -> None:
        """Görevin eski ortak thread'i (OT O3 K5) silinir; `runs` ise koşularının thread'leri de (AM2)."""
        ...

    async def set_level(self, task_id: UUID, level: int, lowered_reason: str | None = None) -> None:
        """Kademe 3'e çıkış (onaylı istek) ya da kendiliğinden iniş (neden yazılır, OT O3)."""
        ...
    async def record_fire(self, task_id: UUID, run_id: UUID) -> None: ...
    async def count(self) -> int: ...

    async def recent_statuses(self, task_id: UUID, n: int) -> list[str]:
        """Son `n` koşunun durumu (yeniden eskiye; pending | running | interrupted | success | error)."""
        ...

    async def runs_today(self, timezone: str) -> int:
        """Kurumun bugün (kurumun saat diliminde, `timezone`) başlayan görev koşuları (`task_runs_per_day`). Dilim
        değerlendirme anında okunur: değişiklik bir sonraki gün sınırından etkili (DZ3 A5)."""
        ...

    async def history(self, task_id: UUID, limit: int) -> list[TaskRun]: ...

    async def awaiting(self, owner_subject: str | None) -> list[TaskApproval]:
        """Onay bekleyen görev işlemleri (OT O2, kademe 2)."""
        ...

    async def count_owned(self, owner_subject: str) -> int: ...
    async def add_event(self, task_id: UUID, body: dict[str, Any],
                        idempotency_key: str | None) -> tuple[UUID, bool]: ...
    async def set_trigger(self, task_id: UUID, secret_enc: str | None, url_hash: str | None) -> None: ...
    async def trigger_credentials(self, task_id: UUID) -> tuple[str | None, str | None]: ...
    async def event(self, event_id: UUID) -> dict[str, Any] | list[Any] | None: ...


class TaskScheduler(Protocol):
    """DBOS'un kendi zamanlayıcısı (create / pause / resume / delete / trigger_schedule); bağlam yalnızca kimlikler."""

    async def create(self, tenant_id: UUID, task_id: UUID, cron: str, timezone: str) -> None:
        """Cron kurumun saat diliminde (`timezone`, IANA; DZ3 A5). Geçersiz cron → AppError(task_schedule_invalid)."""
        ...

    async def replace(self, tenant_id: UUID, task_id: UUID, cron: str, *, enabled: bool, timezone: str) -> None: ...
    async def pause(self, task_id: UUID) -> None: ...
    async def resume(self, task_id: UUID) -> None: ...
    async def delete(self, task_id: UUID) -> None: ...
    async def trigger(self, task_id: UUID) -> None: ...


class TaskRunStarter(Protocol):
    async def start(self, key: str, assistant_slug: str, instructions: str,
                    idempotency_key: str | None = None) -> UUID:
        """Arka plan koşusu (`/v1/runs`, background) görev anahtarıyla; koşu kimliği. Hata → AppError.
        `idempotency_key`: aynı tetik ikinci koşu açmaz, ilk koşunun kimliği döner (CY2)."""
        ...

    async def act(self, key: str, run_id: UUID, action_id: UUID, decision: dict[str, Any]) -> None:
        """Onay bekleyen işleme karar (`/v1/runs/{id}/actions/{action}`, arka planda); sahibin görev anahtarıyla.
        `decision`: {decision: approve | reject | edit | respond, args?, message?} (OT O4)."""
        ...


class LimitChanges(Protocol):
    """Kurum kısıt değişikliklerinin geçmişi (platformun `limit.changed` denetim kaydı): kim, ne zaman."""

    async def recent(self, limit: int) -> list[dict[str, Any]]: ...


class ActionApprovalRepository(Protocol):
    """İkinci onay bekleyen asistan işlemleri (KK-B; `mcp_pending_actions`): istek ve ikinci onay."""

    async def get(self, action_id: UUID, *, lock: bool = False) -> FourEyesAction | None: ...

    async def set_request(self, action_id: UUID, request_id: UUID) -> None: ...

    async def unknown_before(self, action: FourEyesAction, dedupe_h: int) -> bool:
        """Bekleyen işlemin kartındaki uyarı (CY2 Y3): aynı aracın daha önceki yazmasına cevap gelmedi."""
        ...

    async def approve_second(self, action_id: UUID, by: str) -> None: ...

    async def write_counts(self, start: datetime, end: datetime) -> tuple[dict[str, tuple[int, int]], int]:
        """Değer raporu (KK-C): asistan → (çalıştırılan, reddedilen) yazma; görevin onaysız yazma toplamı."""
        ...


class TaskUnit(Protocol):
    """Portalın kiracı işlemi: görevler + sahibinin kaydı (platform) + asistan (studio) + kurum takımı + denetim."""
    @property
    def tasks(self) -> TaskRepository: ...
    @property
    def users(self) -> Members: ...
    @property
    def assistants(self) -> AssistantLookup: ...
    @property
    def tenants(self) -> TenantAccount: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def jobs(self) -> Jobs: ...
    # Kademe 3'ün kapısı (OT O3): ölçüm (evaluation), kurum kuralları ve bağlantı kimliği (connections), dört göz
    @property
    def evals(self) -> EvalRecords: ...
    @property
    def tool_rules(self) -> ToolRuleLookup: ...
    @property
    def mcp(self) -> McpLookup: ...
    @property
    def approvals(self) -> Approvals: ...
    # Kurumun görev ayarları (OT O4 §10): platformun kısıt mekanizması
    @property
    def limits(self) -> LimitsService: ...
    @property
    def actions(self) -> ActionApprovalRepository: ...             # asistan işlemine dört göz (KK-B)
    @property
    def limit_history(self) -> LimitChanges: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


TaskScope = Callable[[UUID], AbstractAsyncContextManager[TaskUnit]]

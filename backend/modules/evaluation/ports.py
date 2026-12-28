"""evaluation'ın dışa bağımlılıkları (H19): uygulamalarını bağlama dosyası verir.

- `EvalUnit` / `EvalScope`: kiracı bağlamlı tek transaction — değerlendirme deposu, asistanın değerlendirmeye
  gereken bilgisi (studio), denetim kaydı (platform), iş kuyruğu ve kısıtlar. Set yazılırken asistanın varlığı aynı
  işlemde denetlenir (ANAYASA §2).
- Barındıran sürecin uyguladığı portlar (`AssistantFacts`, `AssistantProbe`) sözleşmededir (B2).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol
from uuid import UUID

from hisar_core.jobs import Jobs
from hisar_core.limits import Limit
from modules.evaluation.contract import (
    AssistantFacts,
    CaseResult,
    EvalCase,
    EvalRecords,
    EvalRun,
    EvalTarget,
    RunActor,
    RunStatus,
)
from modules.evaluation.domain.estimate import JobCost
from modules.platform.contract import AuditLog


class EvalStore(EvalRecords, Protocol):
    """Altın set, koşular, sonuçlar, kayıtlı araç şemaları (göç 0015, 0040)."""

    async def replace_cases(self, assistant_id: UUID, cases: list[EvalCase]) -> None:
        """Set bütünüyle değişir; kimliği verilen satır korunur."""
        ...

    async def create_run(self, assistant_id: UUID, actor: RunActor, cases: list[EvalCase], draft: dict[str, Any] | None,
                         fingerprint: str | None = None, target: EvalTarget = EvalTarget.DRAFT,
                         version: int | None = None, repeats: int = 1, base_for_run_id: UUID | None = None) -> UUID:
        ...

    async def run_cases(self, run_id: UUID) -> list[EvalCase]:
        """Koşunun başındaki setin anlık görüntüsü."""
        ...

    async def run(self, run_id: UUID, *, lock: bool = False) -> EvalRun | None: ...

    async def run_group(self, run_id: UUID, *, lock: bool = False) -> list[EvalRun]:
        """Koşu, yan yana koşuysa hangi kolla sorulursa sorulsun iki kolu; formun kolu önce. Kilit hep aynı sırayla."""
        ...

    async def runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        """En yeni önce; yan yana koşuda taban kol kendi kolunun ardından."""
        ...

    async def job_costs(self, assistant_id: UUID, limit: int) -> list[JobCost]:
        """Son biten koşuların ölçüleri; yan yana koşunun iki kolu tek kayıt."""
        ...

    async def lock_starts(self) -> None:
        """Kurumun koşu başlatmalarını sıraya koyar; işlem bitince (hata dahil) bırakılır. `active_run` ve `runs_since`
        başlatma kararı için bundan sonra okunur."""
        ...

    async def active_run(self, assistant_id: UUID) -> EvalRun | None: ...

    async def runs_since(self, hours: int) -> int: ...

    async def set_status(self, run_id: UUID, status: RunStatus, error: str | None = None) -> None: ...

    async def results(self, run_id: UUID) -> list[CaseResult]: ...

    async def add_result(self, run_id: UUID, result: CaseResult) -> None:
        """Sonuç + koşu sayaçları; aynı soru ikinci kez yazılmaz (işçi yeniden başlarsa)."""
        ...

    async def save_mock_tools(self, assistant_id: UUID, tools: list[dict[str, Any]]) -> None: ...


class EvalUnit(Protocol):
    @property
    def evals(self) -> EvalStore: ...
    @property
    def assistants(self) -> AssistantFacts: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def jobs(self) -> Jobs: ...

    async def limits(self) -> Mapping[Limit, int]: ...


EvalScope = Callable[[UUID], AbstractAsyncContextManager[EvalUnit]]


class CaseImporter(Protocol):
    def parse(self, filename: str, data: bytes) -> list[EvalCase]:
        """Excel/CSV satırları → vakalar (doğrulanmamış). Bilinmeyen biçim: AppError(unsupported_eval_file)."""
        ...

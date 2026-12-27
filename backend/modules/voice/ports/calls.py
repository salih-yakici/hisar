"""voice modülünün dış bağımlılıkları — görüşmeler (ANAYASA §4): görüşme kaydı ve analizi, saklama maskesi, görüşme
sonucu okuma (ADR-100). Paket: `modules/voice/ports/__init__.py`."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Job
from modules.platform.contract import TenantLimits as TenantLimits  # platform sözleşmesi (kısıtlar), dışa açık
from modules.studio.contract import OutcomeSchema
from modules.voice.contract import OutcomePosition, StoredOutcome
from modules.voice.domain.call_analysis import CallAnalysis
from modules.voice.domain.call_outcome import CallOutcome, OutcomeAbsence
from modules.voice.domain.calls import CallSummary, Turn


@dataclass(frozen=True)
class PendingAnalysis:
    """Analizi bekleyen görüşme: şifreli çağrı anahtarı, kontrol listesi, turlar; sonuç şeması açıksa şema ve görüşme
    günü (ADR-100)."""
    key_sealed: str
    checklist: tuple[str, ...]
    turns: tuple[Turn, ...]
    outcome: OutcomeSchema | None = None
    call_at: datetime | None = None


class TextMasker(Protocol):
    """Kurumun koruma kurallarıyla saklama maskesi (ADR-100): görüşme sonucunun metin alanları için."""

    async def for_tenant(self, tenant_id: UUID) -> Callable[[str, int], str]: ...


class CallLog(Protocol):
    """Sesli görüşme kaydı (RLS; SES S6, S6b): üst veri, turlar ve (varsa) analiz işi aynı transaction'da."""

    async def record(self, tenant_id: UUID, actor: str, call: CallSummary, call_id: UUID | None = None,
                     status: str = "none", key_sealed: str | None = None, job: Job | None = None) -> UUID:
        """Aynı kurumda aynı `call_id` ikinci kez gelirse var olan kayıt kalır; tur ve iş de yazılmaz (CY2 K2)."""
        ...

    async def pending(self, tenant_id: UUID, call_id: UUID) -> PendingAnalysis | None:
        """Analiz bekliyorsa (durum `pending`, metin silinmemiş) girdisi; değilse None."""
        ...

    async def save_analysis(self, tenant_id: UUID, call_id: UUID, analysis: CallAnalysis,
                            outcome: CallOutcome | None = None) -> None:
        """Analiz, (varsa) sonuç belgesi ve `voice.call_outcome_recorded` olayı tek transaction'da (ADR-100); olay
        yalnızca bekleyen analiz bu çağrıyla kapandıysa ve sonuç yazıldıysa."""
        ...

    async def fail_analysis(self, tenant_id: UUID, call_id: UUID, code: str) -> None: ...

    async def purge_outcomes(self, tenant_id: UUID, older_than_days: int) -> int:
        """Süresi dolan görüşme sonuçları silinir (ADR-100); sayı döner."""
        ...

    async def purge_transcripts(self, tenant_id: UUID, older_than_days: int) -> int:
        """Süresi dolan görüşmelerin turları ve analiz metni silinir (üst veri, duygu ve puan kalır); sayı döner."""
        ...


class CallOutcomes(Protocol):
    """Görüşme sonucu okuma (ADR-100, dış API): kurumun sonuçları; başarılı okuma denetim kaydı yazar."""

    async def get(self, tenant_id: UUID, call_id: UUID, by: str) -> StoredOutcome | OutcomeAbsence: ...

    async def page(self, tenant_id: UUID, by: str, *, assistant: str | None, since: datetime | None,
                   until: datetime | None, after: OutcomePosition | None,
                   limit: int) -> tuple[list[StoredOutcome], bool]:
        """En çok `limit` sonuç ve sonraki sayfa var mı."""
        ...

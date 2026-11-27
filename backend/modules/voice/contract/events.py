"""voice olayları (B4, ADR-100): başka modülleri ilgilendiren durum değişiklikleri. Olay verisiyle aynı transaction'da
kuyruklanır (`Events.publish`); argümanlarda yalnızca kimlik (§2 DBOS kuralı, §7.7)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar
from uuid import UUID


@dataclass(frozen=True)
class CallOutcomeRecorded:
    """Görüşmenin sonucu kaydedildi (GS): şeması açık asistanın görüşmesinde analiz sonucu yazdı ve kayıt koşulu
    tuttu. Tüketici: harness (kurumun abone webhook'larına içeriksiz teslim). Görüşme başına bir olay (anahtar görüşme
    kimliği; yeniden deneme aynı işi açar)."""
    NAME: ClassVar[str] = "voice.call_outcome_recorded"
    tenant_id: UUID
    call_id: UUID

    @property
    def key(self) -> str:
        return f"{self.tenant_id}:{self.call_id}"

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.call_id))

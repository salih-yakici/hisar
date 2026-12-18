"""Asistanın plan modu ve iş akışı (PY, docs/03 › Asistan tanımı şeması, docs/07): tanımın `plan_mode` ve `workflow`
alanları. Portal doğrular ve saklar; planı harness kurar ve yürütür."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, is_object
from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from hisar_core.text import clean_text


class PlanMode(StrEnum):
    """Plan modu (PY K12): çok adımlı işte asistan önce planı çıkarır, adımları sırayla yürütür."""
    OFF = "off"                     # plan yok
    WHEN_NEEDED = "when_needed"     # modelin ilk çağrısı karar verir; plansız iş uzarsa plana geçer
    ALWAYS = "always"               # ilk çağrı plandır


# Anahtarı olmayan tanımın modu: plan yok. Varsayılan sözlüğe yazılmaz (kayıtlı sürümlerin parmak izi değişmez).
# Saklı / içe aktarılan eski `planning: true` anahtarı `when_needed` okunur (PY K3; yalnızca okuma yolu, `from_dict`)
DEFAULT_PLAN_MODE = PlanMode.OFF
PLAN_MODES = tuple(m.value for m in PlanMode)
WORKFLOW_TEXT_MAX = 200
# Kurum bağlamı olmayan doğrulamanın (şablon, paket) tavanı; kurumda `plan_steps_per_run` kısıtı geçerli
WORKFLOW_MAX = BOUNDS[Limit.PLAN_STEPS_PER_RUN][1]


@dataclass(frozen=True)
class WorkflowStep:
    """İş akışı satırı (PY K2): planın içermesi gereken adım; `required` → plan bu adımı atlayamaz, düşüremez."""
    text: str
    required: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "required": self.required}


def stored_plan_mode(d: Mapping[str, Any]) -> PlanMode:
    """Saklı tanımın modu: geçerli `plan_mode` → kendisi; yoksa eski `planning: true` → `when_needed`, değilse
    varsayılan (saklanan veri zaten doğrulanmış; bilinmeyen değer geri alma sonrası okumayı bozmasın)."""
    value = d.get("plan_mode")
    if isinstance(value, str) and value in PLAN_MODES:
        return PlanMode(value)
    return PlanMode.WHEN_NEEDED if d.get("planning") is True else DEFAULT_PLAN_MODE


def stored_workflow(value: object) -> tuple[WorkflowStep, ...]:
    """Saklı iş akışı: nesne olmayan satır ve metni olmayan satır atlanır."""
    return tuple(WorkflowStep(str(x["text"]), x.get("required") is True)
                 for x in as_array(value) if is_object(x) and isinstance(x.get("text"), str))


def clean_plan(mode: object, workflow: Sequence[WorkflowStep], *, plan_approval: bool,
               max_rows: int) -> tuple[PlanMode, tuple[WorkflowStep, ...]]:
    """Plan modu, iş akışı ve plan onayı birlikte: değer kümesi dışı mod, boş ya da uzun satır, `max_rows`'u aşan iş
    akışı, plan modu kapalıyken iş akışı ya da plan onayı → 422. Aynı metinli satır birleşir (zorunluluk korunur)."""
    if not isinstance(mode, str) or mode not in PLAN_MODES:
        raise AppError("validation_error", 422, f"Plan modu: {', '.join(PLAN_MODES)}",
                       [{"field": "plan_mode", "issue": "enum"}])
    merged: dict[str, bool] = {}
    for row in workflow:
        text = clean_text(row.text, WORKFLOW_TEXT_MAX, "İş akışı satırı", min_len=1)
        merged[text] = merged.get(text, False) or bool(row.required)
    if len(merged) > max_rows:
        raise AppError("validation_error", 422, f"İş akışı en çok {max_rows} satır",
                       [{"field": "workflow", "issue": f"max:{max_rows}"}])
    if mode == PlanMode.OFF and (merged or plan_approval):
        field = "workflow" if merged else "plan_approval"
        raise AppError("validation_error", 422, "İş akışı ve plan onayı için plan modu açık olmalı",
                       [{"field": field, "issue": "plan_mode_off"}])
    return PlanMode(mode), tuple(WorkflowStep(t, r) for t, r in merged.items())

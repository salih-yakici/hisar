"""Onay kararı (ADR-040, OT O4 / ADR-076): onayla, reddet, **düzenle** (argümanı değiştirip onayla), **not düş**
(işlem yapılmaz, not modele araç sonucu olarak döner). Biçim LangChain `HumanInTheLoopMiddleware`'in karar türleriyle
aynı (`approve` | `reject` | `edit` | `respond`); ara katmanın kendisi kullanılmaz (ADR-059 K2). Bütün kanallar
(portal sohbeti, gömme, `/v1/runs`, Agent Protocol, görev onay kutusu) bu tek doğrulamadan geçer."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_object


class DecisionKind(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
    EDIT = "edit"           # argümanı değiştirip onayla
    RESPOND = "respond"     # işlem yok, not modele döner


DECISIONS = tuple(DecisionKind)
ARGS_MAX_BYTES = 16_000
DECISION_NOTE_MAX = 500


@dataclass(frozen=True)
class Decision:
    id: uuid.UUID
    kind: DecisionKind
    args: dict[str, Any] | None = None      # edit: çalışacak argümanlar (kurum kuralı yeniden değerlendirilir)
    message: str | None = None    # respond: modele dönen not

    @property
    def approved(self) -> bool:
        return self.kind in (DecisionKind.APPROVE, DecisionKind.EDIT)

    def resume(self) -> dict[str, Any]:
        """LangGraph devam değeri (`Command(resume=…)`)."""
        return {"type": self.kind, **({"args": self.args} if self.args is not None else {}),
                **({"message": self.message} if self.message else {})}


def parse(raw: object, action_id: object | None = None) -> Decision:
    """{id?, decision, args?, message?} → Decision. `action_id` verilirse kimlik ondan (uç yolundan)."""
    if not is_object(raw):
        raise AppError("validation_error", 422, "Karar: {decision, args?, message?}")
    kind = raw.get("decision")
    if kind not in DECISIONS:
        raise AppError("validation_error", 422, f"Karar: {' | '.join(DECISIONS)}")
    try:
        ident = uuid.UUID(str(action_id if action_id is not None else raw.get("id")))
    except ValueError:
        raise AppError("validation_error", 422, "İşlem kimliği geçersiz") from None
    kind = DecisionKind(kind)
    args, message = raw.get("args"), raw.get("message")
    if kind == DecisionKind.EDIT:
        if not is_object(args) or len(json.dumps(args, ensure_ascii=False)) > ARGS_MAX_BYTES:
            raise AppError("validation_error", 422, "Düzenle: argümanlar nesne olmalı (en çok 16 KB)")
        return Decision(ident, kind, args)
    if kind == DecisionKind.RESPOND:
        note = " ".join(str(message or "").split())[:DECISION_NOTE_MAX]
        if not note:
            raise AppError("validation_error", 422, "Not düş: not boş olamaz")
        return Decision(ident, kind, message=note)
    return Decision(ident, kind)


def wire(d: Decision) -> dict[str, Any]:
    """Kanallar arası taşıma (`metadata.hisar_action`, `command.action`)."""
    return {"id": str(d.id), "decision": d.kind, **({"args": d.args} if d.args is not None else {}),
            **({"message": d.message} if d.message else {})}


def kind_of(resume: object) -> tuple[str, dict[str, Any] | None, str | None]:
    """WriteGate'in `interrupt` dönüşü: eski biçim düz metin (`approve` | `reject`) ya da `{type, args?, message?}`."""
    if is_object(resume):
        args, note = resume.get("args"), resume.get("message")
        return str(resume.get("type")), args if is_object(args) else None, str(note) if note else None
    return str(resume), None, None

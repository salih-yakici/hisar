"""Araç çağrısı argümanında koruma kuralları (KS, TL kararı madde 14): model cevabındaki argümanın metin yaprakları
(iç içe sözlük / liste; anahtarlar değil) guard'ın kural motoruyla (`evaluate_rules`, uygulanan kurallar, çıktı
tarafı — geçidin cevaptaki argümana uyguladığı taraf) maskelenir; ENGEL kuralı ilk eşleşmede durur. İzle kipinde
uygulanan kurallar yalnızca tabanınkidir (`RuleSnapshot.applied`). İçerik loglanmaz; yalnızca kuralın etiketi."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from hisar_core.json_values import is_array, is_object
from modules.guard.contract import RuleFinding, RuleSnapshot, Side, evaluate_rules


@dataclass(frozen=True)
class ArgumentCheck:
    """`value`: maskelenmiş argüman (değişmediyse girdinin kendisi); `blocked`: ENGEL'de eşleşen kural."""
    value: object
    blocked: RuleFinding | None = None


class _BlockedError(Exception):
    def __init__(self, finding: RuleFinding) -> None:
        super().__init__(finding.tag)
        self.finding = finding


def check_arguments(value: object, snapshot: RuleSnapshot) -> ArgumentCheck:
    def walk(v: object) -> object:
        if isinstance(v, str):
            result = evaluate_rules(snapshot.applied, snapshot.pack, v, Side.OUTPUT)
            if result.blocked is not None:
                raise _BlockedError(result.blocked)
            return result.text
        if is_object(v):
            return {k: walk(x) for k, x in v.items()}
        if is_array(v):
            return [walk(x) for x in v]
        return v

    try:
        masked = walk(value)
    except _BlockedError as blocked:
        return ArgumentCheck(value, blocked.finding)
    return ArgumentCheck(value if masked == value else masked)


# Düz model geçişinde (KS 13b) cevaptaki argüman metni (OpenAI `function.arguments`, JSON dizesi) → denetim
ToolArgsGuard = Callable[[str], ArgumentCheck]


def check_argument_text(raw: str, snapshot: RuleSnapshot) -> ArgumentCheck:
    """JSON ise yaprakları maskelenip yeniden yazılır (değişmediyse aynen); JSON değilse dizenin kendisi denetlenir.
    `value` her zaman `str`."""
    try:
        parsed: object = json.loads(raw)
    except ValueError:
        result = evaluate_rules(snapshot.applied, snapshot.pack, raw, Side.OUTPUT)
        return ArgumentCheck(raw, result.blocked) if result.blocked else ArgumentCheck(result.text)
    checked = check_arguments(parsed, snapshot)
    if checked.blocked is not None:
        return ArgumentCheck(raw, checked.blocked)
    return ArgumentCheck(raw if checked.value is parsed else json.dumps(checked.value, ensure_ascii=False))

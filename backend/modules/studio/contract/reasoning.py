"""Düşünme seviyesi seçimi (RE, ADR-026 eki): asistan tanımı (`reasoning_effort`), ses kanalı (`voice.reasoning_effort`)
ve genel sohbet ayarı aynı kuralı kullanır. Değer kümesi ve temizleme kuralı inference sözleşmesinde
(`ReasoningEffort`, `clean_reasoning`); burada yalnızca saklı değeri okuma ve kayıtta 422."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.inference.contract import ReasoningEffort, ReasoningSpec, clean_reasoning

# Model yeteneği verilmeyen doğrulamada (taslak, ölçüm kurulumu) yalnızca ad denetlenir (MAY'deki `_ANY_SAMPLING` gibi)
_ANY_LEVEL = ReasoningSpec(tuple(ReasoningEffort), ReasoningEffort.NONE, ReasoningEffort.NONE)
UNSUPPORTED = "Bu model bu düşünme seviyesini desteklemiyor"


def stored_reasoning(value: object) -> ReasoningEffort | None:
    """Saklı değer: bilinmeyen ya da eksik → None (gönderilmez; saklanan veri zaten doğrulanmış)."""
    return clean_reasoning(value, _ANY_LEVEL)


def carries_reasoning(raw: Mapping[str, Any]) -> bool:
    """Ham tanımda (şablon YAML'ı, pazaryeri paketi) düşünme seviyesi var mı: `reasoning_effort` ya da
    `voice.reasoning_effort`. Seviye modele bağlı, kurumun asistanında seçilir; şablon ve paket taşımaz (RE)."""
    voice: object = raw.get("voice")
    return "reasoning_effort" in raw or (is_object(voice) and "reasoning_effort" in voice)


def checked_reasoning(value: ReasoningEffort | None, specs: Mapping[str, ReasoningSpec | None] | None, model: str,
                      field: str) -> ReasoningEffort | None:
    """Kayıtta seviye: boş → None. `specs` (rol → modelin yeteneği) verilmezse yalnızca ad; verilirse rolün modelinin
    listesinde olmalı (yeteneği olmayan modelde hiçbir değer geçmez). Değilse 422 `validation_error`, `field` adıyla."""
    if value is None:
        return None
    effort = clean_reasoning(value, _ANY_LEVEL if specs is None else specs.get(model))
    if effort is None:
        raise AppError("validation_error", 422, UNSUPPORTED, [{"field": field, "issue": "unsupported"}])
    return effort

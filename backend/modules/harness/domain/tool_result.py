"""Araç sonucu sözleşmesi (docs/19 §3.3): her sonuç modele tek biçimde gider.

`[sonuç: N kayıt]`, `[sonuç: boş]` ya da `[hata]` etiketi + çıktı + varsa `İpucu:` satırı. Boş sonuç ayrı
işaretlenir: model "yok" demeden önce varsayımını gözden geçirip yeniden dener (harness talimatı). Boş tespiti
temkinli: tanınmayan çıktı "ok" sayılır (yanlış "boş" demektense).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum

from hisar_core.json_values import is_array, is_object
from modules.harness.domain.web_search import NO_RESULTS as NO_WEB_RESULTS

# Yerleşik araçların boş sonuç metinleri (toolbox.py; web araması `domain/web_search.py`)
BUILTIN_EMPTY = frozenset({"Sonuç yok.", "Hazır doküman yok.", "Erişilebilir koleksiyon yok.", "Sonuç boş.",
                           "Doküman boş.", NO_WEB_RESULTS})
LIST_SEARCH_DEPTH = 3       # liste alanı en çok bu derinlikte aranır
_LIST_KEYS = ("issues", "results", "items", "values", "records", "rows", "nodes", "pages", "documents", "entries",
              "data", "resources")


class ToolStatus(StrEnum):
    OK = "ok"
    EMPTY = "empty"
    ERROR = "error"


@dataclass(frozen=True)
class ToolOutcome:
    status: ToolStatus
    count: int | None = None    # tanınan liste uzunluğu (ör. Jira kayıt sayısı)


def classify(text: str, *, failed: bool = False) -> ToolOutcome:
    if failed:
        return ToolOutcome(ToolStatus.ERROR)
    stripped = (text or "").strip()
    if not stripped or stripped in BUILTIN_EMPTY:
        return ToolOutcome(ToolStatus.EMPTY, 0)
    try:
        value = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return ToolOutcome(ToolStatus.OK)
    count = _list_length(value, depth=0)
    if count is None:
        return ToolOutcome(ToolStatus.OK)
    return ToolOutcome(ToolStatus.EMPTY, 0) if count == 0 else ToolOutcome(ToolStatus.OK, count)


def render(outcome: ToolOutcome, text: str, hint: str | None = None) -> str:
    if outcome.status == ToolStatus.ERROR:
        label = "[hata]"
    elif outcome.status == ToolStatus.EMPTY:
        label = "[sonuç: boş]"
    elif outcome.count is not None:
        label = f"[sonuç: {outcome.count} kayıt]"
    else:
        label = "[sonuç]"
    out = f"{label}\n{text}" if text else label
    if hint and outcome.status in (ToolStatus.EMPTY, ToolStatus.ERROR):
        out += f"\nİpucu: {hint}"
    return out


def _list_length(value: object, depth: int) -> int | None:
    """Bilinen liste alanı (issues, results…) ya da üst düzey liste → uzunluk; tanınmazsa None."""
    if is_array(value):
        return len(value)
    if not is_object(value) or depth > LIST_SEARCH_DEPTH:
        return None
    for key in _LIST_KEYS:
        if key in value:
            found = _list_length(value[key], depth + 1)
            if found is not None:
                return found
    return None

"""Bekleme ifadesi kuralları (göç 0096): tür listeden; durum satırı yalnızca araç türlerinde (yazı modu), en çok 80
karakter; sesli cümleler 1–10 tane, her biri en çok 120 karakter, boşluklar sadeleşir, yinelenen düşer. Saf."""
from __future__ import annotations

from typing import Literal, overload

from hisar_core.errors import AppError
from modules.studio.contract import PHRASE_MAX, PHRASES_MAX, STATUS_MAX, TOOL_KINDS, WAIT_KINDS, WaitPhrase


def check_kind(kind: str) -> str:
    if kind not in WAIT_KINDS:
        raise AppError("not_found", 404, "Bekleme ifadesi türü yok")
    return kind


def clean_status(kind: str, status: str | None, *, required: bool) -> str | None:
    text = " ".join((status or "").split()).rstrip(".…") or None
    if kind not in TOOL_KINDS:
        return None                             # ses türlerinde yazı satırı yok
    if text is None and required:
        raise AppError("validation_error", 422, "Durum satırını yaz",
                       details=[{"field": "status", "issue": "required"}])
    if text is not None and len(text) > STATUS_MAX:
        raise AppError("validation_error", 422, f"Durum satırı en çok {STATUS_MAX} karakter",
                       details=[{"field": "status", "issue": "too_long"}])
    return text


@overload
def clean_phrases(phrases: list[str] | None, *, required: Literal[True]) -> tuple[str, ...]: ...
@overload
def clean_phrases(phrases: list[str] | None, *, required: bool) -> tuple[str, ...] | None: ...
def clean_phrases(phrases: list[str] | None, *, required: bool) -> tuple[str, ...] | None:
    out = tuple(dict.fromkeys(t for t in (" ".join(p.split()) for p in (phrases or [])) if t))
    if not out:
        if required:
            raise AppError("validation_error", 422, "En az bir cümle yaz",
                           details=[{"field": "phrases", "issue": "required"}])
        return None
    if len(out) > PHRASES_MAX or any(len(p) > PHRASE_MAX for p in out):
        raise AppError("validation_error", 422, f"En çok {PHRASES_MAX} cümle, her biri en çok {PHRASE_MAX} karakter",
                       details=[{"field": "phrases", "issue": "too_long"}])
    return out


def merge(central: dict[str, WaitPhrase], own: dict[str, tuple[str | None, tuple[str, ...] | None]]
          ) -> dict[str, WaitPhrase]:
    """Kurumun ifadesi alan alan merkezi varsayılanın önüne geçer; boş alan varsayılanı kullanır."""
    out = dict(central)
    for kind, (status, phrases) in own.items():
        base = central.get(kind)
        if base is not None:
            out[kind] = WaitPhrase(base.kind, status or base.status_line, phrases or base.phrases)
    return out

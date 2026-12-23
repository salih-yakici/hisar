"""Kişisel proje kuralları (KPA, ADR-110; hazır prompt PPY): ad, talimat ve prompt sınırları, kurum kısıtı. Saf
fonksiyonlar; sayılar kurumun kısıtından (§7.10), tavanlar saklama CHECK'inden (göç 0128, 0130)."""
from __future__ import annotations

from collections.abc import Mapping

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.conversations.contract import (
    PROJECT_INSTRUCTIONS_MAX,
    PROJECT_NAME_MAX,
    PROJECT_PROMPT_BODY_MAX,
    PROJECT_PROMPT_NAME_MAX,
)

PROJECT_NOT_FOUND = ("project_not_found", 404, "Proje bulunamadı")
PROMPT_NOT_FOUND = ("project_prompt_not_found", 404, "Hazır prompt bulunamadı")
PROJECTS_DISABLED = ("projects_disabled", 403, "Projeler kurumda kapalı")
GUARD_UNAVAILABLE = ("guard_service_unavailable", 503, "Koruma servisine ulaşılamıyor; talimat kaydedilmedi")


def clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= PROJECT_NAME_MAX:
        raise AppError("validation_error", 422, f"Proje adı 1–{PROJECT_NAME_MAX} karakter olmalı")
    return cleaned


def clean_instructions(instructions: str, limits: Mapping[Limit, int]) -> str:
    cleaned = instructions.strip()
    limit = min(limits[Limit.PROJECT_INSTRUCTIONS_CHARS], PROJECT_INSTRUCTIONS_MAX)
    if len(cleaned) > limit:
        raise AppError("validation_error", 422, f"Proje talimatı en çok {limit} karakter olabilir")
    return cleaned


def clean_prompt_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= PROJECT_PROMPT_NAME_MAX:
        raise AppError("validation_error", 422, f"Prompt adı 1–{PROJECT_PROMPT_NAME_MAX} karakter olmalı")
    return cleaned


def clean_prompt_body(body: str, limits: Mapping[Limit, int]) -> str:
    """Tek iletinin sınırı kadar: seçilen prompt olduğu gibi gönderilebilmeli."""
    cleaned = body.strip()
    limit = min(limits[Limit.CHAT_MESSAGE_MAX_CHARS], PROJECT_PROMPT_BODY_MAX)
    if not 1 <= len(cleaned) <= limit:
        raise AppError("validation_error", 422, f"Prompt metni 1–{limit} karakter olmalı")
    return cleaned


def require_open(limits: Mapping[Limit, int]) -> int:
    """Kurumun kişi başı proje sınırı; 0 → projeler kurumda kapalı (403, veri silinmez)."""
    limit = limits[Limit.PROJECTS_PER_USER]
    if limit == 0:
        raise AppError(*PROJECTS_DISABLED)
    return limit


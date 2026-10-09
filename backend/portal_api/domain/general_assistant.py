"""Genel asistan (ADR-037): Sohbet ekranının dokümansız yerleşik asistanı. Kurum açar / kapatır ve talimat ekler;
talimat agent-service'te temel talimatın ardına eklenir (yerine geçmez)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from hisar_core.errors import AppError

GENERAL_SLUG = "genel-asistan"
GENERAL_NAME = "Genel asistan"
GENERAL_MODEL = f"assistant:{GENERAL_SLUG}"
INSTRUCTIONS_MAX = 4000


@dataclass(frozen=True)
class GeneralAssistantSettings:
    enabled: bool = True              # satır yoksa varsayılan: açık, talimatsız
    instructions: str = ""
    changed_by: str | None = None
    changed_at: datetime | None = None


def clean_instructions(text: str | None) -> str:
    text = (text or "").strip()
    if len(text) > INSTRUCTIONS_MAX:
        raise AppError("validation_error", 422, f"Talimat en fazla {INSTRUCTIONS_MAX} karakter")
    return text

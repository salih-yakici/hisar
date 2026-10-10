"""Kurum talimatı (docs/19 §3.1): kurumun bütün asistanlarına uygulanır; katmanlı talimatta platform
kurallarından sonra, asistanın görevinden önce. Çelişkide platform kuralları geçerli."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AgentSettings:
    instructions: str = ""
    changed_by: str | None = None
    changed_at: datetime | None = None

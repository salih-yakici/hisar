"""Sandbox ağ izin listesi (ADR-053): kurumun kod çalıştırmada HTTPS ile çıkabileceği alan adları."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class SandboxDomain:
    id: UUID
    domain: str
    note: str | None
    created_by: str | None
    created_at: datetime
